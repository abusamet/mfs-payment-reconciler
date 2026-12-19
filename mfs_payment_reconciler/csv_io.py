# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Tolerant CSV loading: header aliases for seller sheets and statements."""
from __future__ import annotations

import csv
from .core import Order, Txn

ORDER_ALIASES = {
    "order_id": ["order_id", "order", "invoice", "invoice_no", "id"],
    "phone": ["phone", "mobile", "customer_phone", "number", "customer_number"],
    "amount_due": ["amount_due", "due", "total", "amount", "price", "payable"],
    "provider": ["provider", "method", "wallet", "channel", "payment_method"],
    "claimed_trxid": ["claimed_trxid", "trxid", "trx_id", "transaction_id", "txn_id"],
}
TXN_ALIASES = {
    "trxid": ["trxid", "trx_id", "transaction_id", "txn_id", "id"],
    "amount": ["amount", "credit", "received", "value"],
    "sender": ["sender", "from", "sender_number", "phone", "customer_number", "account"],
    "provider": ["provider", "method", "wallet", "channel"],
    "fee": ["fee", "charge", "commission"],
    "reference": ["reference", "ref", "note", "remarks"],
}


def _rows(path: str, aliases: dict) -> list[dict]:
    with open(path, newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        if not reader.fieldnames:
            return []
        header_map = {}
        lowered = {h.strip().lower().replace(" ", "_"): h for h in reader.fieldnames}
        for field, names in aliases.items():
            for name in names:
                if name in lowered:
                    header_map[field] = lowered[name]
                    break
        out = []
        for raw in reader:
            if not any((v or "").strip() for v in raw.values()):
                continue
            out.append({f: (raw.get(h) or "").strip() for f, h in header_map.items()})
        return out


def load_orders(path: str) -> list[Order]:
    return [Order(order_id=r.get("order_id", ""), phone=r.get("phone", ""),
                  amount_due=r.get("amount_due", "0"), provider=r.get("provider", ""),
                  claimed_trxid=r.get("claimed_trxid", ""))
            for r in _rows(path, ORDER_ALIASES) if r.get("order_id")]


def load_txns(path: str) -> list[Txn]:
    return [Txn(trxid=r.get("trxid", ""), amount=r.get("amount", "0"),
                sender=r.get("sender", ""), provider=r.get("provider", ""),
                fee=r.get("fee", "0"), reference=r.get("reference", ""))
            for r in _rows(path, TXN_ALIASES) if r.get("trxid")]
