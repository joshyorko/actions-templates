# Actions Runtime template review

This directory retains the design baseline. See the [implementation qualification](implementation.md) for current fixture, package and workflow status.

Review **Settlement Check** as the first public application and the **RCC maintenance robot** as the repository's first operational tool. Keep **Document Review Desk** in design until an independently authenticated reviewer can approve a specific revision. These recommendations target `joshyorko/actions-templates`.

| Review question | Deliverable |
|---|---|
| What actually ships? | [Release and template assessment](platform.md) and [artifact digests](evidence/releases.json) |
| What should be distributed? | [Portfolio decision](portfolio.md) and [twelve-sibling audit with Gallery license findings](prior-art.md) |
| How do people, developers and agents use each app? | [Settlement Check](specs/settlement-check.md) and [Document Review Desk](specs/document-review-desk.md) |
| Can I try one? | [Review ZIP](prototype/settlement-check-shorthand.zip), [quickstart](prototype/settlement-check/README.md), [dogfood measurements](dogfood.md) and [packaged browser journey](browser/archive-recovery.txt) |
| How can another agent repeat the proof? | [Project-local PStack verification skill and feature map](prototype/settlement-check/.cursor/skills/verify-settlement-check/SKILL.md) |
| Can we maintain these pins? | [Runnable RCC robot](../maintenance-robot/README.md), [dated dependency inventory](../maintenance-robot/evidence/audit-2026-12-02-shorthand.json), [qualification results](dependency-status.md) and [CI proposal](maintenance-workflow.md) |
| How will independently released templates work offline? | [Distribution contract](distribution.md) and [model checks with negative controls](models/README.md) |
| What needs to happen next? | [Prioritized roadmap](roadmap.md) |
