<p align="center"><img src="assets/banner.svg" alt="mfs-payment-reconciler" width="100%"></p>

# mfs-payment-reconciler

**A screenshot is not a payment — match the claimed TrxID against your own wallet statement before you dispatch.**

![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)
![CI](https://github.com/abusamet/mfs-payment-reconciler/actions/workflows/ci.yml/badge.svg)
![Version](https://img.shields.io/badge/version-0.1.0-blue.svg)
![Python](https://img.shields.io/badge/python-3.10%2B-blue.svg)
![PRs Welcome](https://img.shields.io/badge/PRs-welcome-brightgreen.svg)

## Why This Exists

Bangladesh F-commerce sellers take advance payments on personal or merchant
bKash/Nagad/Rocket numbers, and the "proof" arrives as a chat screenshot.
Screenshots can be edited, a real TrxID can be reused for two orders, the
amount can be short, or the money can go to a number one digit off. Checking
by scrolling your wallet history by hand is slow and easy to get wrong —
one missed mismatch and you ship a parcel that was never paid for.

Existing tools solve different problems: SMS-reading apps and payment
gateways auto-confirm payments in real time (and need your phone/server in
the loop), and ERP modules reconcile inside a full accounting system. This
is the missing middle: a tiny, offline, dependency-free reconciler that
takes the two lists you already have — your orders and your wallet
statement — and returns every exception that needs a human decision.

## Key Features

- **TrxID-first verification** — claimed code must exist in *your* statement
- **Exception statuses** — `matched`, `short_paid`, `over_paid`,
  `trxid_not_found` (possible fake screenshot), `trxid_reused` (one payment
  claimed for multiple orders), `suggested_match`, `unpaid`
- **Sender & provider mismatch warnings** even when the amount matches
- **Unmatched credits** — money in your wallet with no order behind it
  (family transfers mixed into a personal number, unrecorded orders)
- **Duplicate TrxIDs** inside the statement itself
- **Bangla/English customer messages** ready to paste for short, missing,
  and over payments
- **Tolerant CSV input** — header aliases, `+880`/`880`/`01` phone forms,
  Bangla digits, `Tk`/`৳`/comma amounts
- **JSON output + `--strict` exit code** for cron/CI automation
- Zero dependencies, fully offline, your payment data never leaves your machine

## Architecture

<p align="center"><img src="assets/architecture.svg" alt="Architecture" width="100%"></p>

Orders and statement rows are normalized (TrxID, phone, amount, provider),
then matched deterministically: exact TrxID first, reuse detection across
orders, then a clearly-labeled phone+amount suggestion for orders with no
claimed code. Nothing is auto-marked paid on a guess.

## Quick Start

```bash
git clone https://github.com/abusamet/mfs-payment-reconciler.git
cd mfs-payment-reconciler
python -m mfs_payment_reconciler examples/orders.csv examples/statement.csv
```

Output (fictional sample data):

```text
Orders: 6  Statement txns: 5
Due: Tk 8750  Verified received: Tk 3500  Shortfall: Tk 100  Overpaid: Tk 50
Unmatched credits: Tk 1250

[REUSED] INV-1001 due Tk 1450 received Tk 0 trxid BK8A41X2Q9
    ! TrxID BK8A41X2Q9 also claimed for order(s) INV-1005
[SHORT] INV-1002 due Tk 2600 received Tk 2500 trxid BK8B37K7M1
...
[NOT-FOUND] INV-1004 due Tk 1800 received Tk 0 trxid FAKE123456
```

Your own files need these columns (aliases accepted, see `csv_io.py`):

```csv
order_id,phone,amount_due,provider,claimed_trxid
INV-1001,01711111111,1450,bkash,BK8A41X2Q9
```
```csv
trxid,provider,sender,amount,fee
BK8A41X2Q9,bkash,01711111111,1450,0
```

Options: `--lang bn` for Bangla messages, `--json` for machine-readable
output, `--tolerance 1` to accept Tk 1 rounding, `--strict` to exit 2 on
any exception.

Library use:

```python
from mfs_payment_reconciler import Order, Txn, reconcile

report = reconcile(
    [Order(order_id="INV-1", phone="01711111111", amount_due="1450",
           provider="bkash", claimed_trxid="BK8A41X2Q9")],
    [Txn(trxid="BK8A41X2Q9", amount="1450", sender="01711111111", provider="bkash")],
)
print(report["summary"]["clean"])  # True
```

## Agentic Prompts & Automation

- [`prompts/system_agent.md`](prompts/system_agent.md) — system prompt for
  an AI assistant that verifies payments without ever trusting screenshots
- [`prompts/automation_workflow.md`](prompts/automation_workflow.md) —
  daily reconciliation routine, dispatch rules, cron/CI integration

## Honest Limitations

- It reconciles the files you give it; it does not connect to bKash, Nagad,
  or Rocket, read SMS, or verify a TrxID against the provider.
- A `matched` result means the TrxID, amount, and (when present) sender
  agree with your statement — it cannot detect a payment later reversed
  by the provider.
- Fees are parsed but not netted against amounts; record wallet charges
  as an expense in your books, not as a smaller sale.
- Sample data is fictional. Never commit real statements or customer data.

## Roadmap

- Split payments (part bKash + part cash) per order
- Statement parsers for common merchant-portal export layouts
- Date-window matching to flag stale claimed TrxIDs

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Tests: `python -m pytest -q`.

## License

MIT — Copyright (c) 2026 Abu Samet Ibna Haque. See [LICENSE](LICENSE).
