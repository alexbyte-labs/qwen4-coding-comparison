# Cleaning rules for orders_raw.csv

Apply the rules in this order.

1. **Duplicates**: rows with the same `order_id` are duplicates. Keep the first occurrence in file order, drop the rest.
2. **Test orders**: drop orders whose `customer_email` ends with `@test.example` (compare case-insensitively).
3. **Missing amount**: drop orders whose `amount` is empty or `N/A`.
4. **Refunds**: drop orders whose `quantity` is zero or negative.
5. **Dates**: `order_date` appears in three formats: `2026-03-07`, `03/07/2026` (month/day/year), and `7 Mar 2026`. Normalize to `YYYY-MM-DD`.
6. **Amounts**: `amount` may contain a currency symbol, thousands separators, and surrounding spaces, e.g. ` $1,234.50 `. Parse it as a number.
7. **Currency**: `currency` is `USD` or `EUR` (any letter case). Convert EUR to USD at a fixed rate of 1 EUR = 1.10 USD. Round each order's USD amount to 2 decimals.
8. **Emails**: trim spaces and lowercase `customer_email`. A customer is identified by this normalized email.
9. **Categories**: trim spaces and normalize to Title Case, so ` electronics`, `ELECTRONICS` and `Electronics` are the same category `Electronics`.

Revenue is the sum of `amount_usd` over valid orders. `amount` is already the order total; do not multiply by `quantity`.
