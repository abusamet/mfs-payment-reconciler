# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""CLI: mfs-reconcile orders.csv statement.csv [--json] [--lang bn] [--strict]"""
from __future__ import annotations

import argparse
import json
import sys
from decimal import Decimal

from .core import reconcile, customer_message
from .csv_io import load_orders, load_txns

ICON = {"matched": "OK ", "short_paid": "SHORT", "over_paid": "OVER",
        "trxid_not_found": "NOT-FOUND", "trxid_reused": "REUSED",
        "suggested_match": "SUGGEST", "unpaid": "UNPAID"}


def render(report: dict, lang: str = "en") -> str:
    s = report["summary"]
    lines = [
        f"Orders: {s['orders']}  Statement txns: {s['statement_txns']}",
        f"Due: Tk {s['total_due']}  Verified received: Tk {s['total_verified_received']}"
        f"  Shortfall: Tk {s['total_shortfall']}  Overpaid: Tk {s['total_overpaid']}",
        f"Unmatched credits: Tk {s['unmatched_credit_total']}",
        "",
    ]
    for r in report["orders"]:
        lines.append(f"[{ICON.get(r['status'], r['status'])}] {r['order_id']}"
                     f" due Tk {r['amount_due']} received Tk {r['amount_received']}"
                     + (f" trxid {r['trxid']}" if r["trxid"] else "")
                     + (f" suggested {r['suggested_trxid']}" if r["suggested_trxid"] else ""))
        for w in r["warnings"]:
            lines.append(f"    ! {w}")
        msg = customer_message(r, lang)
        if msg:
            lines.append(f"    msg: {msg}")
    if report["unmatched_credits"]:
        lines.append("")
        lines.append("Money in with no matching order:")
        for t in report["unmatched_credits"]:
            lines.append(f"  {t['provider'] or '?'} {t['trxid']} from {t['sender']}"
                         f" Tk {t['amount']}")
    if report["duplicate_statement_trxids"]:
        lines.append("Duplicate TrxIDs inside statement: "
                     + ", ".join(report["duplicate_statement_trxids"]))
    lines.append("")
    lines.append("CLEAN: every order verified." if s["clean"]
                 else "Exceptions above need a decision before dispatch.")
    return "\n".join(lines)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="mfs-reconcile",
                                description="Reconcile bKash/Nagad/Rocket payments "
                                            "against your order list, offline.")
    p.add_argument("orders_csv")
    p.add_argument("statement_csv")
    p.add_argument("--json", action="store_true", help="print JSON report")
    p.add_argument("--lang", choices=["en", "bn"], default="en",
                   help="language for customer follow-up messages")
    p.add_argument("--tolerance", default="0",
                   help="amount difference (Tk) still counted as matched")
    p.add_argument("--strict", action="store_true",
                   help="exit 2 when any exception exists (for automation)")
    args = p.parse_args(argv)
    report = reconcile(load_orders(args.orders_csv), load_txns(args.statement_csv),
                       tolerance=Decimal(args.tolerance))
    print(json.dumps(report, ensure_ascii=False, indent=2) if args.json
          else render(report, args.lang))
    return 2 if (args.strict and not report["summary"]["clean"]) else 0


if __name__ == "__main__":
    sys.exit(main())
