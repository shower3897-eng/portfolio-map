# Portfolio Map

The public portfolio lives at https://shower3897-eng.github.io/portfolio-map/.

The connected Portfolio Map automation reads the private Excel main portfolio,
computes display data locally with `scripts/project_portfolio.py`, and publishes
`data.json`. Never commit or log the workbook, quantities, costs, balances or credentials.

Each public item has exactly four fields: `name`, `weight`, `dailyChange`, `holdingReturn`.
Other JSON fields are update/trading timestamps only.

`scripts/validate_public.py` checks this publication boundary. GitHub Actions only
validates the public snapshot; it does not independently modify or reprice holdings.
The connected daily task is the single writer. Retain the last good snapshot on error.
New symbols require verified mappings.

Original workbook price/cache updates remain subject to their separately approved
cell scope and exact stock-order checks. Publication does not expand those permissions.
The former private Site is not used for display or quotes.
