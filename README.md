# Portfolio Map

The public portfolio lives at https://shower3897-eng.github.io/portfolio-map/.

The connected Portfolio Map automation reads the private Excel main portfolio,
computes display data locally with `scripts/project_portfolio.py`, and publishes
`data.json`. Never commit or log the workbook, account details, cash balances or credentials.
Publish quantity and purchase price only in the approved snapshot and page; avoid
printing workbook inputs in logs.

Each public item has exactly six approved fields: `name`, `weight`, `dailyChange`,
`holdingReturn`, `quantity`, `purchasePrice`. The user approved public quantity and
purchase-price disclosure on 2026-12-14. Equity quantity and purchasePrice are read
from the main portfolio's B and D columns. Cash uses null for both fields.
Other JSON fields are update/trading timestamps only.

`scripts/validate_public.py` checks this publication boundary. GitHub Actions only
validates the public snapshot; it does not independently modify or reprice holdings.
The connected daily task is the single writer. Retain the last good snapshot on error.
New symbols require verified mappings.

Original workbook price/cache updates remain subject to their separately approved
cell scope and actual row-structure checks. Cash and blank rows must never receive
stock prices. Publication approval does not authorize changing source quantities
or purchase prices. Publication does not expand those permissions.
The former private Site is not used for display or quotes.

