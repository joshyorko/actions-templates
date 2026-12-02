# Dependency qualification on Linux x86-64

Audit date 2026-12-02. Each result below is joined by manifest path and SHA-256. A passing row requires application behavior on an actual worker. A dash means a qualifying receipt is absent. A blocked combination may have resolved and run part of its journey. Its receipt records those observations.

[Authoritative indexes and per-platform availability](../maintenance-robot/evidence/audit-2026-12-02-shorthand.json) · [Native CI gates](maintenance-workflow.md) · [Transitive HTTP helper](evidence/http-helper.json)

| Manifest | Original or current bytes | Complete planned update |
|---|---|---|
| `advanced/package.yaml` | [passed](evidence/maintenance-qualification-advanced.json) | [passed](evidence/maintenance-qualification-dakota-candidate-advanced.json) |
| `basic/package.yaml` | [blocked · declared Runtime test task exited 1](evidence/maintenance-qualification-basic.json) | [blocked · declared Runtime test task exited 1 (basic_text_actions missing from module registry)](evidence/maintenance-qualification-dakota-candidate-basic.json) |
| `canvas-query/package.yaml` | [passed](evidence/maintenance-qualification-dakota-source-canvas-query.json) | [passed](evidence/maintenance-qualification-dakota-candidate-canvas-query.json) |
| `maintenance-robot/conda.yaml` | [passed](evidence/maintenance-qualification-dakota-shorthand-robot.json) | Same bytes |
| `mcp-v2-showcase/package.yaml` | [blocked · Runtime exited before discovery](evidence/maintenance-qualification-dakota-source-mcp-v2-showcase.json) | [blocked · Runtime exited before discovery](evidence/maintenance-qualification-dakota-candidate-mcp-v2-showcase.json) |
| `minimal/package.yaml` | [blocked · declared Runtime test task exited 1](evidence/maintenance-qualification-minimal.json) | [blocked · declared Runtime test task exited 1](../maintenance-robot/evidence/candidate-minimal-linux-64.json) |
| `rattler-uv/package.yaml` | [passed](evidence/maintenance-qualification-rattler-uv.json) | [passed](../maintenance-robot/evidence/candidate-rattler-uv-linux-64.json) |
| `review/prototype/settlement-check/package.yaml` | [passed](evidence/maintenance-qualification-dakota-shorthand-settlement.json) | Same bytes |
| `uv-native/package.yaml` | [passed](evidence/maintenance-qualification-baseline.json) | [passed](../maintenance-robot/evidence/candidate-uv-native-linux-64.json) |
| `workflow-producer-consumer/package.yaml` | [blocked · declared Runtime test task exited 1 (no tests collected)](evidence/maintenance-qualification-dakota-source-workflow-producer-consumer.json) | [blocked · declared Runtime test task exited 1 (no tests collected)](../maintenance-robot/evidence/candidate-workflow-producer-consumer-linux-64.json) |

The separate Core-only [uv-native/package.yaml qualification](evidence/workflow-linux/native.json) retained Python 3.12.11 and ran Core 1.1.1. Its receipt applies only to that pair.

## Interpreting older versions

Python stays within the declared minor line. The default RCC uv-runtime provider uses embedded uv 0.9.26's Python download catalog. The conda-forge owner uses its own builds. The policy preserves major versions and the minor line of pre-1.0 tools. A newer major or pre-1.0 minor needs a separate reviewed compatibility change. Candidate selection also requires an eligible package on every declared platform. Existing ranges remain ranges. Each index URL, current pin, selection reason and platform set is in the dated inventory.

The published HTTP helper is transitive here. The observed application worker imported version 1.0.3. Independent native runs on Linux ARM64, Windows x64 and macOS ARM64 remain CI gates.

## RCC provider tools

RCC 18.20.0 selection for the guarded plans. Package inventory below covers the software visible to task code. Traditional manifests use the Runtime compiler.

| Manifest | Layer role | Tool | Version selection | Lock SHA-256 |
|---|---|---|---|---|
| `maintenance-robot/conda.yaml` | 0 · owner | uv-runtime | 0.9.26 · release default | — |
| `maintenance-robot/conda.yaml` | 1 · installer | uv | 0.9.26 · release default | — |
| `rattler-uv/package.yaml` | 0 · owner | rattler | 0.1.0 · release default | — |
| `rattler-uv/package.yaml` | 1 · installer | uv | 0.9.26 · release default | — |
| `review/prototype/settlement-check/package.yaml` | 0 · owner | uv-runtime | 0.9.26 · release default | — |
| `review/prototype/settlement-check/package.yaml` | 1 · installer | uv | 0.9.26 · release default | — |
| `uv-native/package.yaml` | 0 · owner | uv-runtime | 0.9.26 · release default | — |
| `uv-native/package.yaml` | 1 · installer | uv | 0.9.26 · release default | — |

### advanced/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | 3.12.12 | 3.12.16 |
| runtime · conda-forge | uv | `=0.8.17` | 0.13.11 | 0.8.24 | 0.8.17 | 0.8.24 |
| runtime · pypi | actions-core | `=1.0.2` | 1.1.1 | 1.1.1 | 1.0.2 | 1.1.1 |
| runtime · pypi | requests | `=2.32.5` | 2.34.2 | 2.34.2 | 2.32.5 | 2.34.2 |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | 8.4.2 | 8.4.2 |
| dev · conda-forge | types-requests | `=2.32.4.20250913` | 2.33.0.20261030 | 2.33.0.20261030 | 2.32.4.20250913 | 2.33.0.20261030 |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | 0.14.3 | 0.14.14 |
| dev · conda-forge | mypy | `=1.18.2` | 2.4.1 | 1.20.2 | 1.18.2 | 1.20.2 |

### basic/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | — | — |
| runtime · conda-forge | uv | `=0.8.17` | 0.13.11 | 0.8.24 | — | — |
| runtime · pypi | actions-core | `=1.1.0` | 1.1.1 | 1.1.1 | — | — |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | — | — |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | — | — |
| dev · conda-forge | mypy | `=1.18.2` | 2.4.1 | 1.20.2 | — | — |

### canvas-query/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | 3.12.12 | 3.12.16 |
| runtime · conda-forge | uv | `=0.9.26` | 0.13.11 | 0.9.30 | 0.9.26 | 0.9.30 |
| runtime · pypi | actions-core | `=1.0.3` | 1.1.1 | 1.1.1 | 1.0.3 | 1.1.1 |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | 8.4.2 | 8.4.2 |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | 0.14.3 | 0.14.14 |

### maintenance-robot/conda.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · uv-runtime | python | `=3.12.12` | 3.14.2 | 3.12.12 | 3.12.12 | 3.12.12 |
| runtime · pypi | pyyaml | `==6.0.4` | 6.0.4 | 6.0.4 | 6.0.4 | 6.0.4 |
| runtime · pypi | packaging | `==26.4` | 26.4 | 26.4 | 26.4 | 26.4 |

### mcp-v2-showcase/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | — | — |
| runtime · conda-forge | uv | `=0.8.17` | 0.13.11 | 0.8.24 | — | — |
| runtime · pypi | actions-core | `=1.1.0` | 1.1.1 | 1.1.1 | — | — |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | — | — |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | — | — |

### minimal/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | — | — |
| runtime · conda-forge | uv | `=0.8.17` | 0.13.11 | 0.8.24 | — | — |
| runtime · pypi | actions-core | `=1.0.2` | 1.1.1 | 1.1.1 | — | — |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | — | — |
| dev · conda-forge | types-requests | `=2.32.4.20250913` | 2.33.0.20261030 | 2.33.0.20261030 | — | — |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | — | — |
| dev · conda-forge | mypy | `=1.18.2` | 2.4.1 | 1.20.2 | — | — |

### rattler-uv/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.15` | 3.15.2 | 3.12.16 | 3.12.15 | 3.12.16 |
| runtime · conda-forge | zlib | `=1.3.2` | 1.3.2 | 1.3.2 | 1.3.2 | 1.3.2 |
| runtime · pypi | actions-core | `==1.1.0` | 1.1.1 | 1.1.1 | 1.1.0 | 1.1.1 |

### review/prototype/settlement-check/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · uv-runtime | python | `=3.12.12` | 3.14.2 | 3.12.12 | 3.12.12 | 3.12.12 |
| runtime · pypi | actions-core | `==1.1.1` | 1.1.1 | 1.1.1 | 1.1.1 | 1.1.1 |

### uv-native/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · uv-runtime | python | `=3.12.11` | 3.14.2 | 3.12.12 | — | 3.12.12 |
| runtime · pypi | actions-core | `==1.1.0` | 1.1.1 | 1.1.1 | — | 1.1.1 |

### workflow-producer-consumer/package.yaml

| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |
|---|---|---|---|---|---|---|
| runtime · conda-forge | python | `=3.12.12` | 3.15.2 | 3.12.16 | — | — |
| runtime · conda-forge | uv | `=0.8.17` | 0.13.11 | 0.8.24 | — | — |
| runtime · pypi | actions-core | `=1.0.2` | 1.1.1 | 1.1.1 | — | — |
| runtime · pypi | actions-work-items | `=0.4.4` | 0.5.0 | 0.4.4 | — | — |
| runtime · pypi | requests | `>=2.31.0` | 2.34.2 | constraint-preserved | — | — |
| dev · conda-forge | pytest | `=8.4.2` | 9.2.0 | 8.4.2 | — | — |
| dev · conda-forge | ruff | `=0.14.3` | 0.17.6 | 0.14.14 | — | — |
