---
name: verify-settlement-check
description: Drive Settlement Check through the published Actions Runtime, an official MCP client and a clean RCC environment. Use after changing the payment comparison, view, sample or dependency pins.
---

# Verify Settlement Check

## Launch

On Linux x86_64 with Node 20+, Python 3.9+ and the published binaries on PATH, run from the generated project:

```sh
python3 .cursor/skills/verify-settlement-check/scripts/verify.py --out "/tmp/settlement-proof-$(date +%s)-evidence"
```

The helper expects the installed RCC 0.6.1 plugin. Pass `--plugin DIR` for an alternative installation path. It verifies both release binaries through the plugin's explicit expected-digest API. Runtime owns the worker environment. Use a new evidence directory for each run. Network access is required for a clean provider install. The helper installs the official JS client in scratch, or accepts `--client-entry /absolute/path/to/@modelcontextprotocol/client/dist/index.mjs` pointing to an existing 2.0.0 installation.

## Doctor

The helper checks the official client version, release digests and advertised REST operation before calling the app. The first successful tool call proves readiness. For a separately running developer instance, query its OpenAPI without changing state:

```sh
curl -fsS http://127.0.0.1:8080/openapi.json | jq -e '.paths["/api/actions/settlement-check/reconcile-settlement/run"].post'
```

## Drive

The helper creates an embedded starter as a control, copies this application to an empty directory, performs a cold import, starts an authenticated Runtime on an unused loopback port and discovers the view through MCP. It compares the demo, rejects a duplicate, recovers with a balanced settlement and checks unauthenticated REST access. It tests the generated project, changes a CSV header in the disposable copy, and runs the modified application through the public Actions CLI. [Feature map](features/README.md)

## Evidence

Review `mcp.json` for actual tool schemas, per-call inputs, results and rejection. Read `receipt.json` for expected worker versions, measured timings, a customized result, Runtime execution artifact count and test outcome. A missing receipt is an incomplete run. The browser check uses the official external host. In this review checkout its separate instructions and interaction receipts live in `review/browser/README.md` at the review workspace root.

## Cleanup

Each run owns its process group, port, installation key, cache, data directory and generated copies. The helper stops that group and removes scratch in a finally block. Evidence is outside scratch; verify `scratch_removed` in the receipt after exit. Do not attach to an existing instance for this scripted run.

## Helpers

Launch `scripts/verify.py` as shown above. It supplies the scratch paths, URL and transient bearer to `scripts/drive.mjs`; it invokes the JS driver with Node. No credentials belong in either output file. Use PStack Maintain Verification Skill when the tool or the view changes.
