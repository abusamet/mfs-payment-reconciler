# Automation workflow — daily MFS reconciliation

1. Export today's orders (order_id, phone, amount_due, provider,
   claimed_trxid) from your sheet/CRM to `orders.csv`.
2. Export or copy your wallet history (trxid, provider, sender, amount)
   to `statement.csv`. Personal numbers mix family transfers with shop
   income — unmatched credits are exactly what this step surfaces.
3. Run: `python -m mfs_payment_reconciler orders.csv statement.csv --lang bn`
4. Dispatch only `matched` orders. Send the generated follow-up message
   for `short_paid` / `trxid_not_found` / `over_paid`.
5. Investigate `trxid_reused` personally before any dispatch — one real
   payment claimed for two orders is the classic screenshot fraud.
6. In CI or a cron job, add `--strict` so exceptions fail the run, and
   `--json` to feed the report into your CRM or a sheet.
7. Weekly: total `unmatched_credit_total` should trend to zero; persistent
   unmatched money usually means orders taken outside the sheet.
