# Correct an invalid export

## Sub-features

Reject duplicate references, partial pairs and non-cent amounts. Retry without restarting.

## How to get to it (user POV)

Send the same reference twice in the ledger. Read the file and line. Fix the source and resubmit both exports.

## Driving it with the verification skill

Run scripts/verify.py. Find the rejected call and the subsequent two-match, 876-cent balanced result in mcp.json.

## Gotchas

Runtime prefixes the known input error with HTTP 500. A transport failure lacking the row-specific diagnosis fails this case.
