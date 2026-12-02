# Settlement Check

**Build decision.** Qualify this application first. A bookkeeper or operations analyst with two existing exports can answer "Which payments account for the difference in this settlement?" A Python developer can replace the input format while keeping one tool usable from REST, a terminal MCP client and an Apps host. The strongest alternative is a spreadsheet join. The Runtime earns its place when someone repeats the same comparison or needs an agent and a human to see the same exceptions.

## The first close

The seeded day includes a refund, a short payment, an expected payment that never arrived and a settlement-only reference. There are two exact matches. Expected receipts total $227.50 and the settlement totals $206.00. The $21.50 shortfall consists of three individually explainable differences. A user can paste new exports the next day without setting up an account or a ledger connector. They can report the exceptions to the team that owns the books. The Gallery remittance demo and Actual Budget sibling both show a real audience for payment operations. Keeping both inputs caller-supplied removes the need for a live financial service. [Inventory and provenance](../prior-art.md)

## Developer journey

| Step | What the developer does | What they can verify |
|---|---|---|
| Discover | Choose the card "Find missing or mismatched payments in two CSV exports." | The card shows the expected sample shortfall, limits and offline availability. |
| Bootstrap | Today, copy the retained prototype to an empty directory. After catalog support ships, use the proposed `action-server new --name daily-close --template settlement-check`. | Both routes must deliver the same package files for a selected version. The proposed template ID is absent from the released catalog. |
| Orient | Open `README.md`, then `reconciliation.py`. | The two exports, parsing rules and comparison are together. `settlement_actions.py` exposes them. `report.html` displays them. |
| Start | Run `action-server start --address 127.0.0.1`. | The Runtime lists Settlement Check. Python-only dependencies use RCC's UV plan and its pinned interpreter. |
| First result | Call `reconcile_settlement` with `{}`. | The report shows the shortfall and the three references. |
| Modify | Change a sample settlement row from 80.00 to 84.50, then compare again. To accept another bank's export, adapt the parser and docs. | INV-402 stops appearing. The difference becomes −$17.00. |
| Test | Run `action-server devenv task test`; use the project verification skill for the served app. | Confirm cents, signs, duplicate rejection, one-sided input rejection and error recovery through the real endpoint. |
| Connect | Point a streamable HTTP MCP client at `/mcp` with the appropriate bearer key. List tools, call the comparison and inspect `structuredContent`. | A headless client can explain every difference. A compatible Apps client reads the linked resource. |
| Deploy when needed | Run one pinned Runtime process in a non-root container, with a private persistent datadir and authenticated TLS ingress. | On a second client, call the same sample over the intended network boundary. Container and remote support require their own qualification. |

## Human interface

The form starts with two labeled, editable CSV fields. **Compare payments** runs the tool. The first result puts the exception count and signed difference above individual references. The table shows reason, both values and the signed difference. "Absent" distinguishes a missing value from $0.00. Zero net variance can still contain offsetting discrepancies.

On narrow screens the fields stack. The table has a labeled, keyboard-focusable scroll region. An accessible status announces progress and completion. Invalid input keeps the text, clears the obsolete report and gives the file and row when available. A header-only export is a deliberate empty side. Matching exports show the count and total without an empty table. The control disables during the request. A host without view-to-tool calls can display a report and rerun from chat. [Interactive resource](../prototype/settlement-check/report.html)

## Agent and execution contract

| Operation | Input | Result and next action |
|---|---|---|
| `reconcile_settlement` | Omit both CSVs for the example. Otherwise supply both strings with the exact header `reference,amount`. Up to 500 unique references and 64,000 characters per export. Amounts accept signed USD values with at most two decimals. | Read `status`, `matched_count`, `ledger_total_cents`, `settlement_total_cents`, `difference_cents` and `exceptions`. Each exception names the reference, kind, both amounts and difference. Correct invalid input before retrying. |
| Read `ui://settlement-check/report.html` | Discover `_meta.ui.resourceUri` on the tool, then request that URI. | The supplied HTML uses the host's MCP Apps bridge. Its form calls the same tool. |
| HTTP action | POST the same input JSON to `/api/actions/settlement-check/reconcile-settlement/run`. | The same report can feed a scheduled caller. A schedule is unnecessary for the default application. |

Ordinary discovery starts with `tools/list`. A compact-mode client should first inspect the advertised discovery tools and resolve the comparison by name and description. A single default tool requires no prompt or large catalog. The model may summarize the references for a colleague. Row matching, decimal parsing and totals stay in Python. Access to the Runtime exposes the supplied data through its execution and logging policies. The sample uses no provider credentials.

Integer cents and a unique reference own the comparison. A pure function produces one report per call. The app owns no database, queue or durable business artifact. Sending the same two exports yields the same report. Adding a persistent importer would require retention, deletion, ownership and replay policies before a developer gets a useful scorecard. If a team needs a retained case with a human decision, evaluate the Desk separately.

**Acceptance gate.** On a fresh generated directory run the sample in an actual MCP client, fix INV-402, submit a duplicate reference and recover. Verify the signed totals and individual exceptions in both headless and interactive clients. Run history can accumulate sensitive exports on a deployed instance; document operator retention and deletion before enabling real customer records. [Application source and quickstart](../prototype/settlement-check/README.md) · [Platform boundary](../platform.md)
