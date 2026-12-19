# Settlement Check

Compare a USD payment ledger with a settlement export. The report identifies payment references that are missing, unexpected or paid at a different amount. Refunds have negative amounts. Every difference is settlement minus ledger.

The independently versioned `0.2.0` release is qualified with Actions Runtime `1.4.0`, RCC `18.20.0` and Actions Core `1.1.2`.

## Try the sample

With Actions Runtime 1.4.0, RCC 18.20.0 and Actions Core 1.1.2, copy this directory into a clean project and run the command below from the copy. The Runtime prepares Python through RCC. The first run needs access to the tool and Python package sources.

```sh
action-server start --address 127.0.0.1
```

Open the local Runtime at <http://127.0.0.1:8080>. Find **Settlement Check**, run **reconcile_settlement** with both inputs omitted, and inspect the report. If the Runtime prompts for its key, use the local startup instructions. Its OpenAPI description is at <http://127.0.0.1:8080/openapi.json>.

The sample contains two exact matches. INV-402 is $4.50 short, INV-403 is missing $35.00, and INV-405 adds $18.00. The settlement totals $206.00 against an expected $227.50.

## Compare your own exports

Paste both CSVs. Start each with the exact header `reference,amount`. Use a unique case-sensitive reference per file and signed USD amounts, such as `84.50` or `-12.00`. Each file accepts 500 rows and 64,000 characters. A header by itself represents an empty export.

Inputs with duplicate references, ambiguous precision or malformed rows stop the comparison. Fix the reported file and row and rerun. A zero-dollar net difference can still hide exceptions. Use the report's `status` and `exceptions` to decide whether the references agree.

## Connect a client

Configure a streamable HTTP MCP client with <http://127.0.0.1:8080/mcp> and the Runtime's bearer key when enabled. List tools and call `reconcile_settlement` with `{}` for the example. An MCP Apps host can display the linked resource `ui://settlement-check/report.html`. A client that supports server tool calls from its view can also run the **Compare payments** form. Clients can read the same integer-cent report without rendering HTML.

When sending requests directly, the REST operation is `POST /api/actions/settlement-check/reconcile-settlement/run`. Send JSON with `ledger_csv` and `settlement_csv`. Read `difference_cents` and the exceptions' reason, both source values and per-reference difference. An absent amount is null. A zero amount represents a present row.

## Customize and test

To adopt another bank's column names, change the header in `reconciliation.py`, both sample headers and the tool documentation. Update `tests/test_reconciliation.py`, then run:

```sh
action-server devenv task test
action-server devenv task lint
```

`lint` runs the pinned Ruff from `rcc.dev-dependencies`, which only the local development environment installs; `prettify` applies `ruff format` when you want it. Runtime 1.4.0's managed deployment compiler rejects development dependencies, so this manifest targets local and catalog use.

`settlement_actions.py` owns the MCP interface. `reconciliation.py` owns validation, decimal-to-cent conversion and comparison. `report.html` owns the interactive view. Reopen the Runtime after changing action signatures.

The application makes no external service calls or writes to financial systems. The Runtime records executions in its own data directory. Treat pasted CSVs, run history and consumer access as private when evaluating deployment. The sample is synthetic. Stop a foreground Runtime with Ctrl-C.
