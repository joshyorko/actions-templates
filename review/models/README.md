# Review and install lifecycles

Both diagrams come from bounded TLA+ models of proposed behavior. The installed PStack Statechart command used TLC 1.7.4 and Temurin Java 25. The [review report](desk/checked/report.md) and [install report](install/checked/report.md) record the rules and state counts. Full TLC output sits next to each report.

## Document Review Desk

A reviewer can confirm a flagged invoice or return it for correction. Each saved decision carries a request key, the expected revision and the decision. A second tab holding the old revision receives a refresh error. Replaying the exact accepted request returns the original receipt. Reusing its key for different content fails. Exporting the confirmed revision again returns the same logical export.


```mermaid
---
title: "Review one flagged invoice"
---
stateDiagram-v2
  s0: Awaiting review
  s1: Confirmed for export
  s2: Returned for correction
  s3: Export receipt available
  [*] --> s0
  s0 --> s1: reviewer confirms current revision
  s0 --> s2: reviewer requests a correction
  s1 --> s3: generate export receipt
  s2 --> s0: submit corrected invoice
```

The diagram folds requests that leave the invoice unchanged into their existing state. TLC includes denied decisions, unconfirmed export requests, retries and conflicts. The model covers one invoice, two request keys, two possible review rounds and one trusted reviewer with competing submissions. Authorization is an input supplied by a trusted boundary. A real implementation must establish that identity separately from an agent with the Runtime bearer token. An agent-supplied role would invalidate the assumption. Persistence, extraction quality, pagination, crash handling inside transactions, and the bytes in an export are outside the model.

A negative control made an accepted request retry return “refresh”. TLC found the violated replay rule in two steps. The reviewer confirmed, then retried the same command. [Counterexample](desk/negative-control.md)

## Installing a template update

A previous verified release remains available while the candidate downloads. Verification precedes cache insertion. Activation selects a complete cached version. After an interruption the caller can download again, or reuse the verified cached candidate if cache insertion already finished.

```mermaid
---
title: "Install a template update"
---
stateDiagram-v2
  s0: Previous version usable
  s1: Downloading update
  s2: Download complete
  s3: Update stopped, previous version usable
  s4: Archive verified
  s5: Verified copy cached
  s6: New version selected
  [*] --> s0
  s0 --> s1: request update
  s1 --> s2: download finishes
  s1 --> s3: interrupt update
  s2 --> s3: archive fails verification or interrupt update
  s2 --> s4: archive passes verification
  s3 --> s1: request update
  s4 --> s3: interrupt update
  s4 --> s5: store verified content
  s5 --> s3: interrupt update
  s5 --> s6: select cached version
  s3 --> s5: retry with verified cache
```

The chart folds continued use of the selected version into its terminal state. The model covers one updater, one previous release, one candidate and interruption between steps. Archive and manifest verification is a single valid/invalid verdict. The model assumes durable cache insertion and atomic replacement of a single selection pointer. Platform-specific file durability, signature checking, simultaneous writers and project extraction require their own implementation tests.

A negative control cleared the active version on interruption. TLC found that the previous selection disappeared after two steps. The caller started the download and interrupted it. The model also lost progress because it had no usable version from which to retry. [Counterexample](install/negative-control.md)

## Reproduce the checks

Run these commands at the review workspace root. Each run writes fresh scratch output. The skill can locate Java and TLC with mise. To reuse existing local copies, set `JAVA` to a Java 11+ executable and `TLA2TOOLS` to the TLC 1.7.4 JAR. Its SHA-256 is `936a262061c914694dfd669a543be24573c45d5aa0ff20a8b96b23d01e050e88`.

```sh
model_inputs="$PWD/review/models"
model_run=$(mktemp -d)
cp -R "$model_inputs/desk" "$model_inputs/install" "$model_run"
cd "$model_run"
statechart="$HOME/.local/share/pstack/cursor-plugins/pstack/skills/statechart/scripts/statechart"
"$statechart" desk/Review.tla --config desk/Review.cfg --view desk/view.mjs --out review-run
"$statechart" install/Install.tla --config install/Install.cfg --view install/view.mjs --out install-run
```
