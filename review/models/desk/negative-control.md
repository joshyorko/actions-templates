# Review

TLC reached 86 states and 454 steps. The chart draws 4 states and 5 arrows.
The chart does not draw 373 steps that stay in one chart state.

## ExactRetryReturnsPriorDecision breaks
The shortest path has 2 steps:
0. Awaiting review
1. reviewer confirms current revision: Confirmed for export
2. reviewer confirms current revision: Confirmed for export

## Rules that hold
OnlyReviewerDecides, StaleRequestPreservesInvoice, ChangedRequestCannotReuseKey, ExportRequiresHumanConfirmation, AtMostOneExportPerInvoice, OneDecisionPerRevision, NoDeadlock
