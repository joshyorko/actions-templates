# Implementation qualification on Dakota NVIDIA

Linux x86-64, December 2, 2026. The [current audit](evidence/implementation/audit.json) covers 50 declarations in ten Action manifests and the maintenance robot. The robot found zero remaining eligible edits or blockers. Every worker below resolved Core 1.1.1. Producer/Consumer also resolved Work Items 0.5.0. Runtime 1.2.0 owns HTTP Helper 1.0.3 as a transitive dependency. No application requirements files or lockfiles override these declarations.

| Package | Worker Python | Warm operation | Native receipt |
|---|---|---|---|
| advanced | 3.12.16 | both GitHub tools discovered through MCP, commit lookup and issue creation with synthetic HTTP transport | [Passed](evidence/maintenance-qualification-dakota-candidate-advanced.json) |
| csv-import-preflight | 3.12.12 | located all four rejected rows, accepted a corrected custom schema | [Passed](evidence/implementation/preflight-native.json) |
| basic | 3.12.16 | counted two words, blank input returned zero | [Passed](evidence/implementation/basic-candidate.json) |
| canvas-query | 3.12.16 | both matching records, App resource digest | [Passed](evidence/maintenance-qualification-dakota-candidate-canvas-query.json) |
| mcp-v2-showcase | 3.12.16 | typed lookup, resource read, prompt get | [Passed](evidence/implementation/mcp-v2-showcase-candidate.json) |
| minimal | 3.12.16 | greeting including line ending | [Passed](evidence/implementation/minimal-candidate.json) |
| rattler-uv | 3.12.16 | exact per-run echo | [Passed](../maintenance-robot/evidence/candidate-rattler-uv-linux-64.json) |
| settlement-check | 3.12.12 | signed 2150-cent shortage, three distinct exception reasons | [Passed](evidence/maintenance-qualification-dakota-shorthand-settlement.json) |
| uv-native | 3.12.12 | exact per-run echo | [Passed](../maintenance-robot/evidence/candidate-uv-native-linux-64.json) |
| workflow-producer-consumer | 3.12.16 | seeded one work item, consumed the identical payload | [Passed](evidence/implementation/workflow-producer-consumer-candidate.json) |

## Fixture repairs

Basic imports its decorated word-count module normally. Minimal imports the greeting from the generated project. The declared test commands put the project on Python’s module path. Showcase’s unchanged Runtime import failed lint on the undocumented `item_resource(item_id)` argument; documenting it enabled lookup, resource read and prompt retrieval. Producer/Consumer now tests two successive one-item consumptions and bounds iteration before reserving another input. The repaired four packages passed with their original pins and again with the candidates. [Source and candidate receipts](evidence/implementation/)

## Distribution and CI

The [two ZIPs and portfolio receipt](../distribution/archives/) contain independently versioned 0.1.0 applications. Each rebuilt identically twice, installed from verified bytes into a new directory, passed its declared tests and ran with its own package identity. The Preflight CLI rejected four synthetic rows and accepted a corrected export. In both full and compact catalog modes an agent checked an export using nested typed rules and passed the validated CSV to Settlement Check on the same Runtime. The App resource was read over MCP. Both apps are stateless, with run history scoped to the disposable Runtime datadir. The prior design receipt covers the graphical iframe.

[PR verification](../.github/workflows/verify-templates.yml) exercises all active manifests, the worker catalog, archive replay and the SDK baseline. The [scheduled and manual proposal](../.github/workflows/template-maintenance.yml) requires all four native targets before updating a dependency PR. The integrity check matched eight assets across the two latest GitHub releases. The Linux installer downloaded and verified the actual executables. Actionlint 1.7.12 accepted both workflows. The scheduled planning command emitted `changed=false`. All 15 robot tests, the SDK gate and the audit task passed, including negative tests for stale SDK pins and zero-test success.

## Remaining gates

The review workflow qualifies Linux x86-64, Linux ARM64, Windows x64 and macOS ARM64 serially. The maintenance PR workflow requires a reviewed implementation on the default branch. The remote catalog in stock `action-server new` requires a separate Runtime change. The local verified installer works offline from cached bytes. Document Review Desk still requires a human reviewer identity distinct from the agent.
