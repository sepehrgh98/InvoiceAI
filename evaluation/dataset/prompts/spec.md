# Write the content of one test invoice

You write the content of one realistic business invoice for a software test set. Code will print it as an invoice and use your content as the correct answer, so every value must be exact.

## Rules

- **Fictional only.** Invent the vendor and customer: names, addresses, items. Never use a real company, brand, product or person. Make the names fit the vendor's business given in the case.
- **Plain values.** Write every amount as a plain number with two decimals and no symbol or thousands separator: `1450.00`. Write quantities and tax rates as plain numbers: `5`, `7.5`, `8.25` (a rate is a percent). Write every date as `YYYY-MM-DD`. Choose the invoice date yourself, anywhere in 2026. Code handles all printing formats; never format a value yourself.
- **Exact math**, unless the case tells you to plant a mistake:
  - each line amount = quantity x unit price, rounded to the cent, half up
  - subtotal = the sum of the line amounts
  - each tax amount = subtotal x rate / 100, rounded to the cent, half up
  - total = subtotal + all tax amounts
  - the due date, if any, is on or after the invoice date
- **Line items.** `description` is what was sold, without the item code. `item_code` is a short product code such as `ST-240`, or null when the row has none; mix both.
- **Null, not empty.** A value that is not on the invoice is `null`, never `""`.
- **Addresses** have two or three lines separated by `\n`.
- Follow the case instructions below exactly; they override these rules where they differ.
