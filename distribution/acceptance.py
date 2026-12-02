"""Run both verified archives on one released Runtime, in full and compact catalog mode."""
import argparse
from contextlib import closing
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
from urllib.error import URLError

from templates import CATALOG, ROOT, build, digest, install
sys.path.insert(0, str(ROOT / "maintenance-robot"))
from qualify import child_env, command, inventory, rpc_client, spawn, stop
from qualification_cases import require
from sdk_gate import check
import yaml


def journey(mode, rpc):
    listed = rpc("tools/list", {})
    names = {t["name"] for t in listed["tools"]}
    direct = "check_import" in names
    require(direct == (mode == "full"), "Unexpected catalog visibility")

    def call(name, arguments):
        response = rpc("tools/call", {"name": name, "arguments": arguments})
        require(not response.get("isError"), f"{name} returned an error")
        if "structuredContent" in response:
            value = response["structuredContent"]
            return value.get("result", value)
        return json.loads(response["content"][0]["text"])

    catalog = call("catalog_search", {"query": "check_import"})
    require("check_import" in json.dumps(catalog), "Preflight missing from search")
    revision = catalog["revision"]
    description = call("catalog_describe", {"revision": revision, "names": ["check_import"]})
    require("check_import" in json.dumps(description) and not description.get("stale"), "Catalog description missing")
    csv = "reference,amount\nINV-7,34.25"
    preflight = call("catalog_call", {"revision": revision, "name": "check_import", "arguments": {
        "batch": {"csv_text": csv, "rules": {"key_column": "reference", "required_columns": ["amount"]}}}})
    require(preflight["ready"] == 1 and preflight["exceptions"] == [], "Export not accepted")
    settled = call("reconcile_settlement", {"ledger_csv": csv, "settlement_csv": csv.replace("34.25", "30.00")})
    require(settled["difference_cents"] == -425, "Incorrect settlement discrepancy")
    view = rpc("resources/read", {"uri": "ui://settlement-check/report.html"})
    require("Compare payments" in view["contents"][0]["text"], "Packaged App view missing")
    return {"ready_rows": preflight["ready"], "difference_cents": settled["difference_cents"],
            "preflight_directly_listed": direct, "catalog_revision": revision}


def main(packager, output):
    output.mkdir(parents=True, exist_ok=True)
    rcc = shutil.which("rcc")
    runtime = shutil.which("action-server")
    require(rcc and runtime, "Missing platform binaries")
    pins = json.loads((ROOT / ".github/workflows/maintenance/tools.json").read_text())
    from qualify import native_subdir
    for name, binary in (("rcc", rcc), ("action-server", runtime)):
        require(digest(Path(binary).read_bytes()) == pins[native_subdir()][name][1], "Unexpected tool digest")
    report = {"platform": native_subdir(), "runtime": "1.2.0", "rcc": "18.20.0", "archives": {}, "catalog": {}}
    with tempfile.TemporaryDirectory() as folder:
        temp = Path(folder).resolve()
        env = child_env(temp, rcc)
        dirs = []
        for name, entry in CATALOG.items():
            build(name, packager, output)
            archive = output / f"{name}-{entry['version']}.zip"
            dest = temp / name
            identity = digest(archive.read_bytes())
            install(name, archive, identity, dest)
            manifest = dest / "package.yaml"
            check(manifest)
            require(yaml.safe_load(manifest.read_text())["version"] == entry["version"], "Package version mismatch")
            report["archives"][name] = identity
            command([runtime, "devenv", "--datadir", str(temp / ("test-data-" + name)), "task", "test"], dest, env, "archive tests", require_tests=True)
            dirs.extend(["--dir", str(dest)])
        cli = temp / "csv-import-preflight/preflight.py"
        sample = subprocess.run([sys.executable, str(cli)], cwd=temp, capture_output=True, text=True, timeout=15)
        require(sample.returncode == 1 and "Line 5" in sample.stdout, "Operator report missing exception")
        corrected = temp / "corrected.csv"
        corrected.write_text("order_id,customer\nPO-10,Alba\n")
        require("1 ready, 0 rejected" in command([sys.executable, str(cli), str(corrected)], temp, env, "operator correction"),
                "Corrected operator export did not pass")
        for mode in ("full", "compact"):
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
            token = secrets.token_hex(32)
            rpc = rpc_client(port, token)
            with tempfile.TemporaryFile() as log:
                proc = spawn([runtime, "start", *dirs, "--datadir", str(temp/"data"), "--address", "127.0.0.1",
                              "--port", str(port), "--api-key", token, "--mcp-catalog-mode", mode], temp, env, log, log)
                try:
                    deadline = time.monotonic() + 240
                    while time.monotonic() < deadline:
                        require(proc.poll() is None, "Portfolio Runtime exited before discovery")
                        try:
                            rpc("server/discover", {})
                            break
                        except URLError:
                            time.sleep(0.4)
                    report["catalog"][mode] = journey(mode, rpc)
                finally:
                    stop(proc)
        with closing(sqlite3.connect((temp/"data/server.db").as_uri()+"?mode=ro", uri=True)) as db:
            workers = {}
            for name, raw in db.execute("select name, env_json from action_package"):
                worker = json.loads(raw)
                require(Path(worker["CONDA_PREFIX"]).resolve().is_relative_to(temp), "Worker outside isolated state")
                packages = inventory(worker["PYTHON_EXE"], temp, {**env, **worker})
                core = packages["python_distributions"]["actions-core"]
                require(core == "1.1.1", "Worker SDK differs from qualified pin")
                workers[name] = {"core": core, "python": packages["python"]}
            require(len(workers) == 2, "Expected two distinct registered packages")
            report["workers"] = workers
    (output / "verification.json").write_text(json.dumps(report, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("packager", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    main(args.packager, args.output)
