import json, os
from mfs_payment_reconciler.cli import main, render
from mfs_payment_reconciler import reconcile
from mfs_payment_reconciler.csv_io import load_orders, load_txns

EX = os.path.join(os.path.dirname(__file__), "..", "examples")

def test_examples_load_and_reconcile():
    orders = load_orders(os.path.join(EX, "orders.csv"))
    txns = load_txns(os.path.join(EX, "statement.csv"))
    assert len(orders) == 6 and len(txns) == 5
    report = reconcile(orders, txns)
    by_id = {r["order_id"]: r["status"] for r in report["orders"]}
    assert by_id == {"INV-1001": "trxid_reused", "INV-1002": "short_paid",
                     "INV-1003": "over_paid", "INV-1004": "trxid_not_found",
                     "INV-1005": "trxid_reused", "INV-1006": "suggested_match"}
    assert report["summary"]["unmatched_credit_total"] == "1250"

def test_cli_json(capsys):
    rc = main([os.path.join(EX, "orders.csv"), os.path.join(EX, "statement.csv"), "--json"])
    data = json.loads(capsys.readouterr().out)
    assert rc == 0 and data["summary"]["orders"] == 6

def test_cli_strict_exit_code(capsys):
    rc = main([os.path.join(EX, "orders.csv"), os.path.join(EX, "statement.csv"), "--strict"])
    capsys.readouterr(); assert rc == 2

def test_render_mentions_exceptions():
    report = reconcile(load_orders(os.path.join(EX, "orders.csv")),
                       load_txns(os.path.join(EX, "statement.csv")))
    text = render(report, "bn")
    assert "NOT-FOUND" in text and "REUSED" in text and "বাকি" in text

def test_header_aliases(tmp_path):
    o = tmp_path / "o.csv"; s = tmp_path / "s.csv"
    o.write_text("invoice,mobile,total,method,trx_id\nX1,01711111111,100,bkash,BK1\n")
    s.write_text("transaction_id,credit,from,wallet\nBK1,100,01711111111,bkash\n")
    report = reconcile(load_orders(str(o)), load_txns(str(s)))
    assert report["orders"][0]["status"] == "matched"
