# Build and verify an application

The catalog describes two independent 0.1.0 projects, Settlement Check and CSV Import Preflight. Each entry has an explicit source inventory and a qualified Runtime, RCC and worker Core version. The eight embedded starter IDs remain compatibility fixtures. The ZIPs and measurements under `review/prototype` and `review/evidence` are historical review artifacts.

From the repository root on Linux, set `PACKAGER` to `templates/packaging/build_embedded_bundle.py` from the Actions Runtime 1.2.0 release commit. Choose a new directory for the output.

```sh
rcc run -r maintenance-robot/robot.yaml -t sdk-gate --silent
rcc task script -r maintenance-robot/robot.yaml --silent -- python "$PWD/distribution/acceptance.py" "$PACKAGER" "$PWD/dist"
```

Each archive is built twice and compared against the allowlisted source bytes. Verification installs the two ZIPs into separate temporary package directories, exercises each declared test task, and runs them together on one Runtime in full and compact catalog modes. The generated verification.json records archive identities, package identities, worker versions and results. The CI job produces review artifacts with read-only repository permissions.

For offline installation, obtain the archive and its SHA-256 from a trusted review or release record. Use the digest for the exact selected version. The installer accepts an empty or absent parent directory and requires a **new** project directory.

```sh
python3 distribution/templates.py install csv-import-preflight ./csv-import-preflight-0.1.0.zip "$EXPECTED_SHA256" ./my-import-check
```

To update, verify the newer version into a separate project directory, compare local customizations, and switch explicitly. An interrupted download can be discarded and retried. Offline scaffolding needs only the verified local ZIP, this installer and catalog. First worker startup needs cached environments or access to dependency sources. Integration with the stock `action-server new` remote catalog and release signing belong to separate release work.
