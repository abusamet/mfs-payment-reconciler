from decimal import Decimal
from mfs_payment_reconciler import Order, Txn, reconcile, normalize_phone, parse_amount
from mfs_payment_reconciler.core import customer_message, normalize_trxid

def run(orders, txns, **kw):
    return reconcile([Order(**o) for o in orders], [Txn(**t) for t in txns], **kw)

def status(report, oid):
    return next(r for r in report["orders"] if r["order_id"] == oid)

def test_matched():
    r = run([dict(order_id="A", phone="01711111111", amount_due="1450", provider="bkash", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="1450", sender="01711111111", provider="bkash")])
    assert status(r, "A")["status"] == "matched" and r["summary"]["clean"]

def test_short_paid():
    r = run([dict(order_id="A", amount_due="2600", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="2500")])
    a = status(r, "A"); assert a["status"] == "short_paid" and a["difference"] == "-100"
    assert r["summary"]["total_shortfall"] == "100"

def test_over_paid():
    r = run([dict(order_id="A", amount_due="950", claimed_trxid="NG1")],
            [dict(trxid="NG1", amount="1000")])
    assert status(r, "A")["status"] == "over_paid"
    assert r["summary"]["total_overpaid"] == "50"

def test_trxid_not_found_is_unpaid_proof():
    r = run([dict(order_id="A", amount_due="1800", claimed_trxid="FAKE1")], [])
    assert status(r, "A")["status"] == "trxid_not_found"

def test_reused_trxid_flags_both_orders():
    r = run([dict(order_id="A", amount_due="100", claimed_trxid="BK1"),
             dict(order_id="B", amount_due="100", claimed_trxid="bk1")],
            [dict(trxid="BK1", amount="100")])
    assert status(r, "A")["status"] == status(r, "B")["status"] == "trxid_reused"

def test_sender_mismatch_warns_but_matches():
    r = run([dict(order_id="A", phone="01711111111", amount_due="100", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="100", sender="01822222222")])
    a = status(r, "A")
    assert a["status"] == "matched" and any("Sender mismatch" in w for w in a["warnings"])

def test_provider_mismatch_warns():
    r = run([dict(order_id="A", amount_due="100", provider="nagad", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="100", provider="bkash")])
    assert any("Provider mismatch" in w for w in status(r, "A")["warnings"])

def test_suggested_match_by_phone_and_amount():
    r = run([dict(order_id="A", phone="01366666666", amount_due="750", provider="rocket")],
            [dict(trxid="RK1", amount="750", sender="+8801366666666", provider="rocket")])
    a = status(r, "A")
    assert a["status"] == "suggested_match" and a["suggested_trxid"] == "RK1"

def test_unpaid_when_nothing_claimed_or_found():
    r = run([dict(order_id="A", phone="01711111111", amount_due="100")], [])
    assert status(r, "A")["status"] == "unpaid"

def test_unmatched_credit_reported():
    r = run([], [dict(trxid="BK9", amount="500", sender="01799999999", provider="bkash")])
    assert r["summary"]["unmatched_credit_total"] == "500"
    assert r["unmatched_credits"][0]["trxid"] == "BK9"

def test_duplicate_statement_trxid():
    r = run([], [dict(trxid="BK1", amount="100"), dict(trxid="BK1", amount="100")])
    assert r["duplicate_statement_trxids"] == ["BK1"]

def test_tolerance():
    r = run([dict(order_id="A", amount_due="1000", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="999")], tolerance=Decimal("1"))
    assert status(r, "A")["status"] == "matched"

def test_phone_normalization():
    assert normalize_phone("+8801711111111") == "01711111111"
    assert normalize_phone("8801711111111") == "01711111111"
    assert normalize_phone("1711111111") == "01711111111"
    assert normalize_phone("০১৭১১১১১১১১") == "01711111111"

def test_amount_parsing():
    assert parse_amount("1,450") == Decimal("1450")
    assert parse_amount("Tk 950.50") == Decimal("950.50")
    assert parse_amount("৳১২০০") == Decimal("1200")
    assert parse_amount("") == Decimal("0")

def test_trxid_normalization():
    assert normalize_trxid(" bk8a-41x ") == "BK8A41X"

def test_customer_messages_en_bn():
    r = run([dict(order_id="A", amount_due="2600", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="2500")])
    a = status(r, "A")
    assert "remaining Tk 100" in customer_message(a, "en")
    assert "বাকি 100" in customer_message(a, "bn")

def test_no_message_for_matched():
    r = run([dict(order_id="A", amount_due="100", claimed_trxid="BK1")],
            [dict(trxid="BK1", amount="100")])
    assert customer_message(status(r, "A")) == ""

def test_totals():
    r = run([dict(order_id="A", amount_due="100", claimed_trxid="BK1"),
             dict(order_id="B", amount_due="200", claimed_trxid="BK2")],
            [dict(trxid="BK1", amount="100"), dict(trxid="BK2", amount="150")])
    s = r["summary"]
    assert s["total_due"] == "300" and s["total_verified_received"] == "250"
    assert s["counts"] == {"matched": 1, "short_paid": 1} and not s["clean"]
