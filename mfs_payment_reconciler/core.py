# SPDX-License-Identifier: MIT
# Author: Abu Samet Ibna Haque
"""Match a seller's order list against their own mobile-wallet statement.

The rule this library enforces: a payment is real only when the TrxID the
customer claims appears in the seller's own wallet history, for the right
amount, from the expected sender. Screenshots prove nothing.

Everything is offline and deterministic. No network, no SMS reading, no
gateway: you export two CSVs (orders you took, statement you received) and
get back every exception that needs a human decision.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation

BANGLA_DIGITS = str.maketrans("০১২৩৪৫৬৭৮৯", "0123456789")
PROVIDERS = {"bkash", "nagad", "rocket", "upay", "mcash", "cellfin"}


def _ascii_digits(text: str) -> str:
    return str(text).translate(BANGLA_DIGITS)


def normalize_trxid(raw: str | None) -> str:
    """Upper-case, strip spaces/hyphens. Empty string when absent."""
    if not raw:
        return ""
    return re.sub(r"[\s\-]", "", _ascii_digits(raw)).upper()


def normalize_phone(raw: str | None) -> str:
    """Normalize a Bangladeshi mobile to 01XXXXXXXXX form, else return digits."""
    if not raw:
        return ""
    digits = re.sub(r"\D", "", _ascii_digits(raw))
    if digits.startswith("880") and len(digits) == 13:
        digits = digits[2:]
    elif digits.startswith("88") and len(digits) == 13:
        digits = digits[2:]
    if len(digits) == 10 and digits.startswith("1"):
        digits = "0" + digits
    return digits


def parse_amount(raw) -> Decimal:
    """Parse '1,450', '৳1450.00', 'Tk 1450', Bangla digits -> Decimal."""
    if isinstance(raw, Decimal):
        return raw
    if isinstance(raw, (int, float)):
        return Decimal(str(raw))
    text = _ascii_digits(str(raw or "")).replace(",", "")
    text = re.sub(r"(?i)(tk\.?|bdt|৳)", "", text).strip()
    if not text:
        return Decimal("0")
    try:
        return Decimal(text)
    except InvalidOperation:
        m = re.search(r"-?\d+(\.\d+)?", text)
        return Decimal(m.group(0)) if m else Decimal("0")


def normalize_provider(raw: str | None) -> str:
    text = re.sub(r"[^a-z]", "", str(raw or "").lower())
    aliases = {"bkash": "bkash", "nagad": "nagad", "rocket": "rocket",
               "dbbl": "rocket", "upay": "upay", "mcash": "mcash", "cellfin": "cellfin"}
    return aliases.get(text, text)


@dataclass
class Order:
    order_id: str
    phone: str = ""
    amount_due: Decimal = Decimal("0")
    provider: str = ""
    claimed_trxid: str = ""

    def __post_init__(self):
        self.phone = normalize_phone(self.phone)
        self.amount_due = parse_amount(self.amount_due)
        self.provider = normalize_provider(self.provider)
        self.claimed_trxid = normalize_trxid(self.claimed_trxid)


@dataclass
class Txn:
    trxid: str
    amount: Decimal = Decimal("0")
    sender: str = ""
    provider: str = ""
    fee: Decimal = Decimal("0")
    reference: str = ""

    def __post_init__(self):
        self.trxid = normalize_trxid(self.trxid)
        self.amount = parse_amount(self.amount)
        self.fee = parse_amount(self.fee)
        self.sender = normalize_phone(self.sender)
        self.provider = normalize_provider(self.provider)


@dataclass
class OrderResult:
    order_id: str
    status: str
    amount_due: Decimal
    amount_received: Decimal = Decimal("0")
    difference: Decimal = Decimal("0")  # received - due
    trxid: str = ""
    warnings: list = field(default_factory=list)
    suggested_trxid: str = ""

    def to_dict(self) -> dict:
        return {
            "order_id": self.order_id, "status": self.status,
            "amount_due": str(self.amount_due),
            "amount_received": str(self.amount_received),
            "difference": str(self.difference), "trxid": self.trxid,
            "warnings": self.warnings, "suggested_trxid": self.suggested_trxid,
        }


def reconcile(orders: list[Order], txns: list[Txn],
              tolerance: Decimal = Decimal("0")) -> dict:
    """Reconcile orders against statement transactions.

    Statuses: matched, short_paid, over_paid, trxid_not_found (claimed code
    absent from your statement - treat as unpaid), trxid_reused (same code
    claimed for more than one order), suggested_match (no code claimed but
    an unmatched credit fits phone+amount), unpaid (nothing claimed/found).
    """
    tolerance = parse_amount(tolerance)
    by_trxid: dict[str, list[Txn]] = {}
    for t in txns:
        if t.trxid:
            by_trxid.setdefault(t.trxid, []).append(t)
    duplicate_statement_trxids = sorted(k for k, v in by_trxid.items() if len(v) > 1)

    claims: dict[str, list[str]] = {}
    for o in orders:
        if o.claimed_trxid:
            claims.setdefault(o.claimed_trxid, []).append(o.order_id)
    reused = {k: v for k, v in claims.items() if len(v) > 1}

    used_trxids: set[str] = set()
    results: list[OrderResult] = []

    for o in orders:
        r = OrderResult(order_id=o.order_id, status="unpaid",
                        amount_due=o.amount_due, trxid=o.claimed_trxid)
        if o.claimed_trxid and o.claimed_trxid in reused:
            r.status = "trxid_reused"
            r.warnings.append(
                f"TrxID {o.claimed_trxid} also claimed for order(s) "
                + ", ".join(x for x in reused[o.claimed_trxid] if x != o.order_id))
            results.append(r)
            continue
        if o.claimed_trxid:
            found = by_trxid.get(o.claimed_trxid)
            if not found:
                r.status = "trxid_not_found"
                r.warnings.append("Claimed TrxID is not in your wallet statement; "
                                  "do not ship on screenshot proof alone.")
                results.append(r)
                continue
            t = found[0]
            used_trxids.add(t.trxid)
            r.amount_received = t.amount
            r.difference = t.amount - o.amount_due
            if o.provider and t.provider and o.provider != t.provider:
                r.warnings.append(f"Provider mismatch: order says {o.provider}, "
                                  f"statement says {t.provider}.")
            if o.phone and t.sender and o.phone != t.sender:
                r.warnings.append(f"Sender mismatch: order phone {o.phone}, "
                                  f"paid from {t.sender}.")
            if abs(r.difference) <= tolerance:
                r.status = "matched"
            elif r.difference < 0:
                r.status = "short_paid"
            else:
                r.status = "over_paid"
            results.append(r)
            continue
        # No TrxID claimed: look for an unmatched credit that fits.
        suggestion = ""
        for t in txns:
            if t.trxid in used_trxids or t.trxid in claims:
                continue
            if o.phone and t.sender == o.phone and abs(t.amount - o.amount_due) <= tolerance:
                if not o.provider or not t.provider or o.provider == t.provider:
                    suggestion = t.trxid
                    break
        if suggestion:
            r.status = "suggested_match"
            r.suggested_trxid = suggestion
            r.warnings.append("No TrxID claimed, but an unmatched credit matches "
                              "phone and amount. Confirm with the customer first.")
        results.append(r)

    unmatched_credits = [t for t in txns if t.trxid not in used_trxids
                         and t.trxid not in claims]
    counts: dict[str, int] = {}
    for r in results:
        counts[r.status] = counts.get(r.status, 0) + 1
    summary = {
        "orders": len(orders),
        "statement_txns": len(txns),
        "counts": counts,
        "total_due": str(sum((o.amount_due for o in orders), Decimal("0"))),
        "total_verified_received": str(sum(
            (r.amount_received for r in results
             if r.status in ("matched", "short_paid", "over_paid")), Decimal("0"))),
        "total_shortfall": str(sum(
            (-r.difference for r in results if r.status == "short_paid"), Decimal("0"))),
        "total_overpaid": str(sum(
            (r.difference for r in results if r.status == "over_paid"), Decimal("0"))),
        "unmatched_credit_total": str(sum(
            (t.amount for t in unmatched_credits), Decimal("0"))),
        "clean": all(r.status == "matched" for r in results) and not unmatched_credits,
    }
    return {
        "summary": summary,
        "orders": [r.to_dict() for r in results],
        "unmatched_credits": [
            {"trxid": t.trxid, "provider": t.provider, "sender": t.sender,
             "amount": str(t.amount)} for t in unmatched_credits],
        "duplicate_statement_trxids": duplicate_statement_trxids,
    }


MESSAGES = {
    "short_paid": {
        "en": "Assalamu alaikum, we received Tk {received} for order {order_id}, "
              "but the total is Tk {due}. Please send the remaining Tk {short} "
              "and share the new TrxID.",
        "bn": "আসসালামু আলাইকুম, আপনার অর্ডার {order_id}-এর জন্য {received} টাকা পেয়েছি, "
              "কিন্তু মোট {due} টাকা। বাকি {short} টাকা পাঠিয়ে নতুন TrxID টি জানাবেন।",
    },
    "trxid_not_found": {
        "en": "Assalamu alaikum, the TrxID {trxid} for order {order_id} does not "
              "appear in our wallet history. Please check the number you sent "
              "to and share the correct TrxID.",
        "bn": "আসসালামু আলাইকুম, অর্ডার {order_id}-এর TrxID {trxid} আমাদের ওয়ালেট "
              "হিস্ট্রিতে পাওয়া যাচ্ছে না। কোন নম্বরে পাঠিয়েছেন যাচাই করে সঠিক TrxID জানাবেন।",
    },
    "over_paid": {
        "en": "Assalamu alaikum, we received Tk {received} for order {order_id} "
              "(total Tk {due}). The extra Tk {extra} is kept as your credit / "
              "will be refunded as you prefer.",
        "bn": "আসসালামু আলাইকুম, অর্ডার {order_id}-এর জন্য {received} টাকা পেয়েছি "
              "(মোট {due} টাকা)। অতিরিক্ত {extra} টাকা আপনার ক্রেডিট হিসেবে থাকবে / "
              "আপনার পছন্দমতো ফেরত দেওয়া হবে।",
    },
}


def customer_message(result: dict, lang: str = "en") -> str:
    """Ready-to-send follow-up text for an exception, '' when none needed."""
    template = MESSAGES.get(result["status"], {}).get(lang) or \
        MESSAGES.get(result["status"], {}).get("en", "")
    if not template:
        return ""
    due = Decimal(result["amount_due"]); received = Decimal(result["amount_received"])
    return template.format(order_id=result["order_id"], trxid=result["trxid"],
                           due=due, received=received,
                           short=due - received, extra=received - due)
