#!/usr/bin/env python3
"""Drive a clean, private Settlement Check installation on Linux x86_64."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = Path(__file__).resolve().parent
APP = HERE.parents[3]
DIGESTS = {
    "action-server": "8d92cd36788f1a434ae31cb590bf26462f0391ca99838bef8c685f7e1d9f7cba",
    "rcc": "b771816ae1f051528867ea4f9ee4fbdc1f47220203b79f083e7b7dc2e22fb72b",
}


def verified_tools(plugin):
    """Use the installed RCC plugin's explicit expected-release digest mode."""
    sys.path.insert(0, str(plugin / "bootstrapper/src"))
    from rcc_bootstrapper.policy import verify_binary_before_execution
    return {name: str(verify_binary_before_execution(name, shutil.which(name),
                         expected_sha256=digest)[0]) for name, digest in DIGESTS.items()}


def stop_group(process):
    # The distribution launcher can exit before its frozen Runtime child.
    for sig in [signal.SIGTERM, signal.SIGKILL]:
        try:
            os.killpg(process.pid, sig)
        except ProcessLookupError:
            break
        try:
            process.wait(timeout=4)
        except subprocess.TimeoutExpired:
            continue
        time.sleep(.2)
    process.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True, help="New evidence directory")
    parser.add_argument("--client-entry", type=Path, help="Existing official 2.0.0 dist/index.mjs")
    parser.add_argument("--plugin", type=Path, default=Path.home()/".codex/plugins/cache/plugins/rcc/0.6.1")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=False)
    if platform.system() != "Linux" or platform.machine() not in {"amd64","x86_64"}:
        raise RuntimeError("Release pins in this verification skill cover Linux x86_64")
    tools = verified_tools(args.plugin.resolve())
    record = {"platform":platform.platform(), "plugin":args.plugin.name, "digests":DIGESTS,
              "load_average":os.getloadavg(), "seconds":{}, "source_sha256":{
                  f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in APP.iterdir() if f.is_file()}}
    with tempfile.TemporaryDirectory(prefix="settlement-proof-") as scratch:
        root = Path(scratch)
        data = root/"data"
        project = root/"project"
        env = os.environ | {"ACTIONS_HOME":str(root/"rcc"), "ROBOCORP_HOME":str(root/"rcc"),
                            "UV_CACHE_DIR":str(root/"uv"), "UV_PYTHON_INSTALL_DIR":str(root/"python"),
                            "ACTIONS_RUNTIME_RCC_BINARY":tools["rcc"], "NO_COLOR":"1",
                            "PYTHONDONTWRITEBYTECODE":"1"}
        key = secrets.token_urlsafe(32)
        def run(command, label, cwd=root, limit=180):
            start = time.monotonic()
            result = subprocess.run(command, cwd=cwd, env=env, capture_output=True, text=True, timeout=limit)
            record["seconds"][label] = round(time.monotonic()-start, 3)
            if result.returncode:
                raise RuntimeError(f"{label} failed: "+(result.stderr+result.stdout)[-1400:].replace(key,"[redacted]"))
            return result.stdout
        # Client setup and the embedded control measurement precede the app clock.
        entry = args.client_entry
        if entry is None:
            run(["npm","install","--prefix",str(root/"client"),"--ignore-scripts","--no-audit","--no-fund",
                 "@modelcontextprotocol/client@2.0.0"],"client_install")
            entry = root/"client/node_modules/@modelcontextprotocol/client/dist/index.mjs"
        entry = entry.resolve()
        assert json.loads((entry.parents[1]/"package.json").read_text())["version"] == "2.0.0"
        run([tools["action-server"],"new","--name","control","--template","uv-native"],"embedded_scaffold")
        assert (root/"control"/"uv_native_actions.py").is_file()
        # Empty environment cache for the app. Unpacking the installed binary is outside this clock.
        started = time.time()
        tick = time.monotonic()
        shutil.copytree(APP,project,ignore=shutil.ignore_patterns("__pycache__",".cursor",".pytest_cache"))
        record["seconds"]["copy_app_into_empty_directory"] = round(time.monotonic()-tick,4)
        run([tools["action-server"],"import","--datadir",str(data)],"cold_environment_and_import",project)
        info = json.loads(next((data/"env-info").glob("*.json")).read_text())
        worker = info["environ"]["PYTHON_EXE"]
        record["worker"] = json.loads(run([worker,"-c",
            "import sys,json,importlib.metadata as m; print(json.dumps(dict(python=sys.version.split()[0], core=m.version('actions-core'))))"],"worker_inventory"))
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        address = f"http://127.0.0.1:{port}"
        env.update(MCP_CLIENT_ENTRY=str(entry), SETTLEMENT_URL=address, SETTLEMENT_TEST_KEY=key,
                   SETTLEMENT_FIRST=str(root/"first"), SETTLEMENT_TRANSCRIPT=str(out/"mcp.json"))
        start = time.monotonic()
        launch_wall = time.time()
        with (root/"runtime.log").open("w") as log:
            process = subprocess.Popen([tools["action-server"],"start","--address","127.0.0.1",
                "--port",str(port),"--datadir",str(data),"--api-key",key],cwd=project,env=env,
                stdout=log,stderr=log,start_new_session=True)
            try:
                route="/api/actions/settlement-check/reconcile-settlement/run"
                while time.monotonic()-start < 90:
                    if process.poll() is not None:
                        raise RuntimeError("Runtime exited before readiness")
                    try:
                        with urllib.request.urlopen(address+"/openapi.json",timeout=2) as response:
                            if route in json.load(response)["paths"]:
                                break
                    except OSError:
                        pass
                    time.sleep(.15)
                else:
                    raise RuntimeError("Timed out waiting for the application route")
                record["seconds"]["warm_start_to_openapi"] = round(time.monotonic()-start,3)
                run(["node",str(HERE/"drive.mjs")],"mcp_journey",project)
                record["seconds"]["warm_start_to_useful_mcp_result"] = round(int((root/"first").read_text())/1000-launch_wall,3)
                record["seconds"]["copy_to_first_verified_mcp_result"] = round(int((root/"first").read_text())/1000-started,3)
            finally:
                stop_group(process)
        results = list((data/"artifacts").glob("*/__action_server_result.json"))
        assert any('INV-403' in f.read_text() for f in results)
        record["runtime_result_files"] = len(results)
        record["tests"] = run([worker,"-m","unittest","discover","-s","tests"],"tests_in_resolved_python",project).strip() or "passed"
        # Customize only the staged project. Run the public action again with that export dialect.
        source = project/"reconciliation.py"
        source.write_text(source.read_text().replace('!= ["reference", "amount"]', '!= ["reference", "usd"]'))
        custom = "reference,usd\nQ-77,23.50"
        (root/"custom.json").write_text(json.dumps({"ledger_csv":custom,"settlement_csv":custom}))
        run([worker,"-m","actions","run","settlement_actions.py","-a","reconcile_settlement","--json-input",
             str(root/"custom.json"),"--json-output",str(root/"result.json"),"-o",str(root/"artifacts")],"customized_cli",project)
        cli_envelope = json.loads((root/"result.json").read_text())
        assert cli_envelope["status"] == "PASS"
        custom_result = cli_envelope["result"]
        assert custom_result["status"] == "balanced" and custom_result["ledger_total_cents"] == 2350
        record["customization"] = custom_result
        source.write_bytes((APP/"reconciliation.py").read_bytes())
        # Exercise the author's ordinary dev task independently of runtime serving.
        try:
            run([tools["action-server"],"devenv","task","test"],"declared_dev_task",project)
            record["declared_dev_task"] = "passed"
        except RuntimeError as error:
            record["declared_dev_task"] = str(error)
        record["configuration"] = {"app_settings":0,"external_business_credentials":0,
            "client":"one loopback endpoint with bearer", "test_prerequisites":"installed verified binaries, RCC plugin, Node and official SDK"}
    record["scratch_removed"] = not root.exists()
    (out/"receipt.json").write_text(json.dumps(record,indent=2)+"\n")
    print(out/"receipt.json")


if __name__ == "__main__":
    main()
