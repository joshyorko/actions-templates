# Document Review Desk

**Decision under review.** Reserve a second catalog slot for a case that must survive restarts and cross a human decision boundary. Ship only after the generated application proves that boundary.

## The work

An accounts-payable reviewer receives an invoice with a questionable field. The record needs a reason, a source excerpt and a durable decision before the team can export it. A generic document assistant can summarize a page. The reviewer needs to know exactly which revision they approved and what a colleague can safely export tomorrow.

Start with one synthetic structured document for **North Pier Supplies**, INV-702, with a field marked "due date unclear." Its excerpt reads "Payment due 04/05"; the extraction supplied April 5. A reviewer can return that revision for an unambiguous source date. After the supplier supplies "5 April 2027," a new revision can be confirmed and exported. The application will neither pay the invoice nor change accounting records. Default ingestion accepts bounded JSON and plain text. A PDF or OCR adapter can later produce the same input from a real document. The local Gallery already provides page extraction and knowledge-base search. Use the original source location alongside each flagged field. [Prior-art evidence](../prior-art.md#the-gallery-changes-the-shortlist)

## Developer journey

All commands in this table are **proposed contracts** for the future template. The checked lifecycle model is available now.

| Step | User action | Observable outcome |
|---|---|---|
| Discover | Read "Resolve uncertain document fields before exporting a record." | The catalog states the single-reviewer, local-trust boundary and shows one flagged field. |
| Bootstrap | `action-server new --name intake --template document-review-desk` in a clean parent. | A pinned package, one synthetic case and a reviewer utility appear. External catalog support is a prerequisite. |
| Orient | Read `sample/invoice.json`, `rules.py` and `review.py`. | The document, rule that raised the flag, and owner of decisions are identifiable. |
| Start | `python3 review.py init --sample`, then `action-server start --address 127.0.0.1`. | One seeded record is visible. Rerunning setup preserves decisions. Initialization uses a private local data directory. |
| First result | Call `list_flagged_documents`, then `inspect_document` for INV-702. | Read the extracted value alongside the exact source text and open the two-field comparison in a compatible Apps host. |
| Modify | Add a rule for missing purchase-order references and stage the supplied second fixture. | A second case appears with its own reason and source location. |
| Test | `action-server devenv task test`, followed by a fresh end-to-end run. | A returned record cannot be exported. Retrying a successful decision returns its existing receipt. An old revision cannot overwrite a new one. |
| Connect MCP | Configure a read-only agent client at `/mcp` on the review deployment. | Agent tools discover and inspect the case. The client's credential cannot admit a human decision. |
| Deploy when needed | Start with one trusted reviewer and a private data volume. For remote or multi-user operation, require authenticated reviewer principals and scoped source/export reads. | Demonstrate a foreign-reader denial, an agent decision denial, a two-reviewer stale conflict, and restart recovery on the deployed boundary. |

## Human interface

The released package-owned MCP Apps mechanism can present list and inspection views. The read-only view shows the action required and who can take it. For an initial local release, a separate operator command performs the consequential action. Enable graphical decision buttons only after a real identity-bearing host passes the authority checks.

```text
Document Review Desk                  Flagged 1    Confirmed 0
───────────────────────────────────────────────────────────────
INV-702  North Pier Supplies                       Revision 1
Due date needs confirmation
Extracted value     5 April 2027
Source excerpt      “Payment due 04/05”            Page 1
Reviewer action     Return for an unambiguous due date
Decision history    Awaiting first review
───────────────────────────────────────────────────────────────
Read-only client    Give the reviewer case INV-702, revision 1
```

A human with the operator utility can run `python3 review.py decide INV-702 --revision 1 --return --reason "Please supply an ISO date" --request-id r1`. The utility displays the source excerpt, expected revision and intended decision before asking for confirmation on the terminal. A graphical version can reuse the same decision transaction with explicit Confirm and Return actions. Show the persisted receipt and the reading-order position of the next flagged case. Returned cases display the reason until a new revision arrives.

At phone width, place the case list above the detail and stack proposed value over source. Label the excerpt with its page or text offsets. Keyboard users must reach case navigation, field evidence and decision independently. An empty queue states "No flagged documents"; a missing source disables decisions. A stale case reloads the new revision and preserves a draft reason without submitting it. After a connection loss, retrieve the receipt by request ID before retrying. A screen reader announces the resulting decision or conflict.

## Agent contract

The public MCP package exposes two read operations and one resource. This small catalog fits a default tool list. In compact mode clients discover the list and inspect operations through the advertised catalog; the view URI comes from tool metadata.

| Proposed call | Request | Reply |
|---|---|---|
| `list_flagged_documents` | Optional opaque cursor and bounded page size, default 20 | `{items:[{case_id,revision,vendor,reasons}],next_cursor}`. Zero items is success. |
| `inspect_document` | `case_id`, optional `expected_revision` | Current status, revision, extracted fields, reason codes, bounded cited excerpts and decision history. A stale expected revision yields `refresh_required`. Missing and unauthorized IDs share a safe unavailable response. |
| `resources/read` | URI `ui://document-review-desk/case.html` from tool metadata | An inline case view. Source and decisions come from the authorized inspect call. A document path, digest or URI is never an access grant. |

An agent can draft a supplier question with citations. The user decides whether to send it. Dates and arithmetic follow fixed parsing rules. A model can suggest extraction candidates with provenance; only deterministic rules or an explicit reviewer decision can change export eligibility.

## Decision authority and execution

Use one SQLite database to own cases, immutable revisions, source excerpts, decisions and export receipts. Parse staged input and validate field sizes before opening the write transaction. Derive the case ID from the import manifest. Store source bytes or bounded excerpts and a SHA-256 digest as part of the revision. An incoming change creates a revision. A duplicate import of the same case and bytes recovers the existing one. A changed source invalidates the prior revision for a new decision.

The proposed operator utility owns `stage`, `decide` and `export`. Confirm or return with the tuple of case, expected revision, choice and request ID. Use a unique request ID plus a conditional revision update in the same transaction as the decision. Exact replay returns the stored receipt. Changed input under the same key returns `request_conflict`. Export reads one confirmed revision and writes its canonical JSON with a digest to an operator-selected destination using a temporary file and atomic replacement. Keep one export receipt per revision. A missing file can be regenerated from the immutable record and digest. A failure before export confirmation leaves a recoverable pending export.

The Runtime process reads a read-only database connection. For a real human-only guarantee the hosting boundary must also deny its OS principal write access, direct reviewer-command execution and writable mounts. An agent with a shell running as the reviewer already has reviewer power. The same-account local demonstration cannot establish that security property. A separate read-only container or service account plus a reviewer-owned writer is one qualifying deployment. A shared bearer key, tool labels and hidden buttons do not establish a reviewer identity.

The released synthetic invoice example already implements SQL, scoped result artifacts, Canvas, approval and fenced Work Item execution for a particular transaction. Reuse its tested authority contracts if they become installable and authorized for arbitrary packages. A new generic web service, synthetic actor baked into production, or a copy of its worker pipeline would add avoidable trust decisions to this Desk. Work Items can become appropriate if ingestion and processing acquire distinct ownership or require durable asynchronous retries. [Release example](https://github.com/joshyorko/actions/tree/9ac8bc591422e12a3a6e583cbac07a12b09e387a/action_server/examples/invoice_reconciliation)

**Acceptance gate.** Drive a flagged case through return, corrected revision, confirmation and export. Compare output bytes with the confirmed revision. Exercise crash recovery, racing decisions, stale and duplicate delivery, a failed source read and unauthorized inspection or export. Prove isolation in the actual deployment and reconnect in an Apps-capable client before promoting a remote reviewer UI. Approval, replay and export eligibility have a bounded abstract model. Identity, output-file recovery, SQL transactions and accessible rendering still need executable application proof. [Statechart, boundaries and reproduction](../models/README.md)
