# Find the mismatches

## Sub-features

Compare the sample, two new exports or two header-only files. Inspect missing, extra and short payments.

## How to get to it (user POV)

Discover reconcile_settlement in the client. Omit both inputs for the sample. Supply both for real exports.

## Driving it with the verification skill

Run scripts/verify.py. Find the synthetic sample call in mcp.json. INV-402, INV-403 and INV-405 must explain exactly −2150 cents.

## Gotchas

Zero net difference can conceal two offsetting exceptions. Use status and the exception rows.
