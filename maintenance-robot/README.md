# Maintain Actions template dependencies

Run the audit from the template repository root with RCC 18.20.0. It reads every discovered application manifest and its own environment. The default task writes one JSON report. The input manifests stay byte-for-byte intact.

```sh
rcc run -r maintenance-robot/robot.yaml -t sdk-gate --silent
rcc run -r maintenance-robot/robot.yaml -t audit --silent
rcc run -r maintenance-robot/robot.yaml -t test --silent
```

Open `maintenance-robot/output/audit.json` for the dated package index URLs, declared pins or constraints, latest stable releases, eligible candidates, available architectures, and blockers. Each manifest has a source digest and a candidate digest. Index discovery needs HTTPS access to PyPI, Anaconda and the tagged UV source catalog. No account is required.

## Stage an SDK update for one template

Set up a disposable copy and use its absolute path. Invoke the robot from the source checkout. The output directory can be new or contain the identical previous stage. A different existing stage is rejected.

```sh
work=$(mktemp -d)
rcc task script -r maintenance-robot/robot.yaml --silent -- python "$PWD/maintenance-robot/maintain.py" \
  --root "$PWD" --manifest uv-native/package.yaml --only actions-core \
  --report "$work/plan.json" --stage "$work/changes"
```

When the plan contains a change, copy the reviewed template into a new disposable checkout. Overlay the changed manifest and run the real qualification entry point.

```sh
mkdir -p "$work/checkout"
cp -R uv-native "$work/checkout/"
cp "$work/changes/uv-native/package.yaml" "$work/checkout/uv-native/package.yaml"
rcc task script -r maintenance-robot/robot.yaml --silent -- python "$PWD/maintenance-robot/qualify.py" \
  --root "$work/checkout" --manifest uv-native/package.yaml --report "$work/native.json"
```

Each successful application receipt identifies the OS, Runtime and RCC, candidate manifest digest, cold and warm user operations, and the installed pins. Preserve the receipt with the manifest it measured. To qualify the maintenance robot itself, include its directory and the uv-native fixture in the disposable copy and pass `--manifest maintenance-robot/conda.yaml`. Automated checks use a complete isolated checkout. Only a complete native promotion matrix qualifies an edit for a maintenance PR.

## Selection policy

The report's `provider_tools` map lists the environment owner and subsequent installers in layer order. An empty list means the manifest uses the traditional dependency map. Versions are declarations or RCC release defaults. The robot fingerprints a declared lock and records inheritance without copying its contents. Custom tool selections block automated staging. A task-visible Conda or PyPI `uv` stays in the package inventory. The released default UV installer uses embedded uv 0.9.26 independently of that task package. [RCC tool selection](https://github.com/joshyorko/rcc/blob/v18.20.0/conda/provider_runtime.go#L19) · [Layer defaults and lock inheritance](https://github.com/joshyorko/rcc/blob/v18.20.0/conda/provider_schema.go#L185)

- The allowlist names file paths and couples packages by function. An SDK run inspects each present Core, HTTP helper, and Work Items declaration in the selected manifests. Packages keep their individual versions. The selector accepts the canonical lowercase package name. [Policy](policy.json)
- The planner reads runtime and development dependency maps, including flow lists and quoted pins. It reads ordered RCC layers and both guarded shorthand formats. An Action nests the conda-forge/PyPI mapping. A robot nests a list and groups its PyPI packages under `pip:`. The package manager selects the installer. The YAML parser identifies exact scalar positions. The writer splices only the version span, reparses, and compares the resulting pin inventory. Ambiguous anchors, duplicate keys, custom channels and unrecognized shapes block the stage. A new template needs an allowlist entry and a native behavior recipe. [Parser](manifests.py) · [Recipes](qualification_cases.py)
- Stable means published, non-prerelease, non-development, and for PyPI at least one non-yanked file. Candidates retain their major version and Python minor. Pre-1.0 packages also retain their minor. A newer family such as Work Items 0.5 from 0.4 needs a separately reviewed policy and behavior change. A declared range keeps its operator and must have an eligible artifact on each target. No automatic downgrade. [Selection](indexes.py)
- The Conda index uses the main label on conda-forge and its per-file subdirectories. The PyPI preflight checks per-file Python requirements and wheel tags for the declared CPython. It conservatively requires a wheel for every target. Linux uses manylinux; minimum glibc and macOS deployment versions, transitive constraints, Conda builds for the specific Python, and the actual loader are settled by the native solve and execution.
- The uv-runtime catalog belongs to the exact embedded UV 0.9.26 shipped with RCC 18.20.0. Its available CPython downloads differ from conda-forge. A template's explicit UV task dependency is separate. Custom provider executables and tool locks require a new policy before automatic maintenance.
- Supported targets are Linux x86-64, Linux ARM64, and Windows AMD64. These have both Runtime 1.4.0 and RCC 18.20.0 published executables. Runtime 1.4.0 pauses macOS delivery, so macOS ARM64 leaves the qualification matrix until a Runtime release publishes it again. [Runtime assets](https://github.com/joshyorko/actions/releases/tag/actions-runtime-1.4.0) · [RCC assets](https://github.com/joshyorko/rcc/releases/tag/v18.20.0)
- Requests use public allowlisted origins, two at most per index on transient failure, a 15-second socket timeout and a 32 MiB response cap. A run caches each fetched index in memory. Discovery caps the batch at 64 manifests and each YAML input at 256 KiB. An unavailable index, incompatible family, invalid manifest or missing platform artifact prevents all stage publication.
- The robot writes changed manifests into a temporary sibling and renames the whole stage after validation. Source files never change in place. Machine reports contain dependency metadata, relative paths and digests. No package hooks run during audit. Qualification executes reviewed application code from the candidate in disposable environments.

## Evidence and maintenance flow

The historical design audit includes every direct runtime and development declaration in the eight inherited examples, the application prototype and this robot. `qualified_pin: null` in the audit means the index lookup itself provides no native receipt. Pass a trusted `--receipt native.json` for each native run to annotate matching source or candidate manifest hashes. Each row then also records `qualified_by_digest` where available and fills `qualified_pin` only for a common version verified for one manifest digest on every target. Receipt annotations do not change staging or promotion. Compare the exact `validated_pins`, manifest digest and platform in the qualification receipt before reporting an installed version. The release-owned HTTP helper is absent from the direct manifests; Runtime 1.2.0's published wheel requires `actions-http-helper>=1.0.3,<2.0.0`. On 2026-12-02 PyPI listed 1.0.3 (universal wheel SHA-256 `46ed7ce0e0d3e2e05456d937b5b24bc9dfa0d7d4b98f8119b9fdf00d4fa7e9f9`). It does not need a new application pin. [Audit](evidence/audit-2026-12-02-shorthand.json) · [Helper release](https://pypi.org/project/actions-http-helper/1.0.3/) · [Runtime wheel](https://pypi.org/project/actions-runtime/1.2.0/)

The proposal stages a single dependency change set, runs the candidate applications and the robot on native runners, and updates one review branch after every required receipt passes. The PR job checks the source commit and manifest digests. Publication and archive packaging have their own release process. The workflow has been exercised locally in parts. Its hosted runner matrix requires review and execution in GitHub Actions. [Proposed workflow](../.github/workflows/template-maintenance.yml)

The robot adapts the allowlisted package-update task in robot-templates at main commit `89dade6f13c1696cfcb091e95a59484456cb4e46`. Its upstream updater reads configured targets and checks PyPI versions. Here the source comes from each declared layer, the package group owns eligibility, and promotion requires the generated app to run. [Upstream maintenance robot](https://github.com/joshyorko/robot-templates/tree/89dade6f13c1696cfcb091e95a59484456cb4e46/maintenance-robot)
