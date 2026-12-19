# Independent application distribution

Settlement Check and CSV Import Preflight are independently versioned as `0.2.0`. Their release compatibility tuple is Actions Runtime `1.4.0`, RCC `18.20.0`, and Actions Core `1.1.2`. Both apps use synthetic inputs and require no service credentials. The eight embedded Runtime starters remain unchanged; the ZIPs and measurements under `review/prototype` and `review/evidence` are historical review artifacts.

## Build the Runtime catalog assets

`distribution/catalog.json` is the repository's **build inventory**: it maps each app to its source directory, version, compatibility pins and exact file list. It is not the Runtime wire catalog. `release_catalog.py` emits one deterministic ZIP per app plus the distinct Runtime 1.4.0 `catalog.json`, its independently usable `catalog.sha256`, and `SHA256SUMS`.

Build from a reviewed, clean commit into a new output directory:

```sh
python3 distribution/release_catalog.py \
  --output /tmp/template-release-assets \
  --release-tag templates-v0.2.0 \
  --revision 1 \
  --source-commit "$(git rev-parse HEAD)"
```

The builder fixes ZIP timestamps, permissions, member order and storage mode. It refuses unsafe paths, changed or unpinned manifests, incompatible versions, malformed release identities and output-directory overwrites. Each archive URL names its exact asset under the selected immutable GitHub Release tag. Increment the catalog revision for each new catalog; never rewrite a tag or replace an uploaded asset.

## Runtime 1.4.0 acceptance

The PR workflow downloads the released, unmodified Linux Runtime 1.4.0 and verifies its SHA-256 and the pinned RCC 18.20.0 digest. It then uses the stock CLI to:

- reject a wrong independently supplied catalog digest without caching templates;
- refresh the valid catalog and list both exact app versions;
- fetch and validate both archive digests and inventories;
- stop the fixture server and scaffold both apps with `action-server new --offline`;
- run both declared test tasks and execute both Actions with synthetic data; and
- inventory the isolated workers to confirm Actions Core `1.1.2`.

The pre-publication fixture serves the exact generated catalog and ZIP bytes at their immutable GitHub release URLs through a loopback TLS proxy; the stock Runtime binary, catalog format, catalog digest, archives and CLI calls are not patched. Its receipt is **local-candidate verification only**. It does not establish that public release URLs work, and must not be reported as public verification. Runtime 1.4.0 publishes Linux x86-64, Linux ARM64 and Windows x86-64 binaries; it has no macOS binary. The external-catalog CLI acceptance therefore runs on Linux x86-64. The existing `distribution/acceptance.py` remains an additional embedded/archive compatibility journey, not proof of public-catalog availability.

To reproduce the stock CLI run with installed or downloaded tools:

```sh
python3 distribution/stock_cli_acceptance.py \
  --runtime /path/to/action-server-1.4.0 \
  --rcc /path/to/rcc-18.20.0 \
  --release-tag templates-v0.2.0 \
  --revision 1 \
  --output /tmp/runtime-1.4-template-acceptance
```

## Gated draft and public release boundary

The manual `Prepare gated template release draft` workflow is restricted to the default branch and uses the `templates-release` GitHub Environment. Configure that Environment with Josh as a required reviewer, restrict deployments to the default branch, and protect `templates-v*` tags against update/deletion while allowing this gated job to create a new tag. The job runs the same stock CLI acceptance before calling `publish_draft.py`. The publisher creates only a **draft** release, uploads missing assets, checks GitHub's reported SHA-256 values, and never uses an overwrite operation. A public release is not created by this workflow.

The gated workflow artifact includes `catalog.sha256`, which is the trust value to preserve independently from the release assets. A consumer must obtain this digest from the reviewed workflow artifact or another independently trusted record, not by trusting a digest downloaded beside an untrusted catalog. The eventual public CLI command has this form:

```sh
action-server templates refresh \
  --catalog-url https://github.com/joshyorko/actions-templates/releases/download/templates-v0.2.0/catalog.json \
  --catalog-sha256 "$TRUSTED_CATALOG_SHA256"
action-server templates list --json
action-server new --name ./csv-import-preflight \
  --template csv-import-preflight --template-version 0.2.0 --offline
```

The local-candidate receipt is not a substitute for running the unmodified stock CLI against the real public URL with the independently trusted digest. Do not announce or claim a public release verification until that public-asset check has passed and its receipt is retained. This checkout does not create or publish a release.

### Retry and rollback

- To retry an interrupted draft upload, rerun the same workflow run with the same tag, source commit and revision. The publisher skips an existing asset only when GitHub reports the exact expected digest. A mismatch, extra asset, moved tag or non-draft release is a hard stop. Never delete a conflicting asset and retry with `--clobber`.
- If candidate source or bytes need correction before publication, use a new release tag and a new catalog revision; retain the incomplete draft for review or have a maintainer explicitly remove it. Existing release bytes and historical evidence are never rewritten by the builder or publisher.
- After publication, do not replace an archive or move a tag to roll back. Publish a new immutable tag at a strictly higher catalog revision, republishing the last-known-good app bytes under that tag with matching digests. Then distribute the new catalog's independently trusted digest. Existing clients keep their verified cache until they explicitly refresh; offline scaffolding continues from that cache.

## Existing embedded archive check

The repository also retains an acceptance path for its older embedded-template packaging format. From the repository root, set `PACKAGER` to `templates/packaging/build_embedded_bundle.py` at the reviewed Actions Runtime release commit, then run:

```sh
rcc run -r maintenance-robot/robot.yaml -t sdk-gate --silent
rcc task script -r maintenance-robot/robot.yaml --silent -- \
  python "$PWD/distribution/acceptance.py" "$PACKAGER" "$PWD/dist"
```

That check builds each tracked project twice, compares all archived bytes with the allowlisted inventory, tests both projects, and exercises them together on the embedded Runtime path. It does not upload or modify any distribution asset.
