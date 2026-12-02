# Two reasons to install an Actions application

Lead with **Settlement Check**. Put **Document Review Desk** behind a separate acceptance decision. The first answers a question with data the operator already has. The second preserves a human decision across correction, restart and export. Publish the second only when an agent credential cannot authorize that decision. These are adoption hypotheses drawn from working examples. No customer interviews or adoption measurements took place.

| Application and user | First useful outcome | Reason to keep it | Release decision |
|---|---|---|---|
| Settlement Check · settlement analyst, bookkeeper, Python tool author | Name the specific payments that explain a $21.50 shortfall. Paste another pair without a connector or account. | A spreadsheet join is a credible alternative. A typed, repeatable comparison lets people and agents ask the same question and get the same answer. | Qualify first. The review includes source and a runnable prototype. [Specification](specs/settlement-check.md) |
| Document Review Desk · finance operations reviewer, automation engineer, MCP Apps developer | Put a flagged field beside its source; record why one revision was returned; export only the confirmed replacement. | Read and decision authority differ. Source evidence, restart recovery and an auditable receipt justify persistent state and an intentional review interface. | Design only. Require human identity, revisions, persistent decisions and evidence access before a catalog entry. [Specification](specs/document-review-desk.md) |

## What shaped the choice

The nearest precedents already do substantial work. The Gallery remittance workflow validates, reconciles and escalates. Runtime's synthetic invoice example compares invoices with purchase orders and ledger lines, reviews a sealed result and executes an approved Work Item. Settlement Check instead performs a payment-reference join on two user-supplied exports. It has no ledger credentials, oracle, approval pipeline or business database. Packaging the existing invoice example remains the better choice when all three sources and a fenced worker are actual requirements. [Sibling audit](prior-art.md) · [Released invoice example](https://github.com/joshyorko/actions/blob/9ac8bc591422e12a3a6e583cbac07a12b09e387a/action_server/examples/invoice_reconciliation/README.md)

The Gallery Document Explorer extracts and cites pages. The Desk starts at the point an extracted field needs a human answer. An identified reviewer, immutable source revision and successful export distinguish it from a second reconciliation calculator. Use original fixtures and implementation. The sibling audit found different licenses in nested Gallery packages. [Gallery evidence and license boundaries](prior-art.md#the-gallery-changes-the-shortlist)

The maintenance robot is the repository operator's application. A targeted release check that prepares, runs and rejects an incompatible generated template addresses the GitHub engineering workflow more directly than a general GitHub connector. Keep that robot in the proposed repository's maintenance area. Exclude its contributor credentials, schedules and PR permissions from generated user apps.

## Candidates held back

| Candidate | Which user need survives | Decision |
|---|---|---|
| Agent research workspace | Collect cited evidence for a decision. | A broadly useful workspace needs source acquisition, persistence and model access. The local Codex Action Server already owns thread/control workflows. Reconsider if a narrow offline evidence job is stronger than a folder and editor. |
| Enterprise browser automation | Recover a failed step and retain a receipt. | The order bot demonstrates the receipt. A default browser environment, changing sites, logins and external writes make a poor first result. Keep browser execution as a targeted recipe. |
| GitHub or Fizzy engineering operations | Decide which change warrants human review. | Use the maintenance robot for a specific repository task. GitHub/Fizzy connectors need tenant credentials and access policy. A separate developer-facing template needs a distinct job. |
| General data exploration | Give a clear answer about a bounded dataset. | Free-form SQL brings more access and ambiguity than a two-source comparison requires. Keep spreadsheet readers and scoped provider queries as optional adapters. |
| Generic workflow execution or approved RPA | See which task ran and whether recovery is safe. | Existing process tools already implement execution. A blank runner lacks a business result. Revisit durable queues when a named application needs independently retryable jobs. |
| Transcription, OCR or model extraction | Derive new information from unstructured inputs. | Real inference has value. Media dependencies, model downloads and variable output postpone the first useful result. Make extraction an optional Desk extension after a deterministic synthetic flow works. |
| Separate UV, Rattler and micromamba apps | Reproduce an environment with the right native dependencies. | Retain provider fixtures and run provider admission tests. Show the implementation choice inside each template's manifest. |
| Echo, word count, catalog search and MCP surface tour | Check transport, action discovery, package installation and offline scaffolding. | Keep fixtures. Distribute one minimal offline starter and link developers to relevant examples when extending a real application. |

## Review with practitioners

Give an analyst two unfamiliar exports, including a zero-net pair with offsetting exceptions. Ask which references they would investigate and why. A usable result names the affected payments without opening a notebook. Give a reviewer an ambiguous field, a corrected revision and an old browser tab. Watch them return the first revision, confirm the second and recover the correct export after restart. Record confusion, retries and time to the business outcome. The first exercise tests utility; the second also tests authority. Keep the second portfolio slot open if evidence does not support it.
