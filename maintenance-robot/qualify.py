"""Qualify approved template manifests in isolated RCC environments on a native runner."""
import argparse
import contextlib
import hashlib
import json
import os
import platform
import re
import secrets
import shutil
import signal
import socket
import sqlite3
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import ProxyHandler, Request, build_opener

import yaml
from packaging.specifiers import SpecifierSet
from packaging.utils import canonicalize_name

from manifests import pins
from qualification_cases import exercise, require

APPS = {
    f"{name}/package.yaml": name for name in
    ("minimal", "basic", "advanced", "canvas-query", "mcp-v2-showcase",
     "workflow-producer-consumer", "uv-native", "rattler-uv")
}
APPS["review/prototype/settlement-check/package.yaml"] = "settlement-check"
APPS["applications/csv-import-preflight/package.yaml"] = "csv-import-preflight"
ROBOT = "maintenance-robot/conda.yaml"
PROTOCOL = "2026-07-28"
INVENTORY = """
import importlib.metadata as md,json,sys,platform
from pathlib import Path
conda={}
for record in (Path(sys.prefix)/"conda-meta").glob("*.json"):
    info=json.loads(record.read_text(encoding="utf-8"))
    conda[info["name"]]=info["version"]
print(json.dumps({"python":platform.python_version(),"conda":conda,
                  "python_distributions":{d.metadata["Name"].lower():d.version for d in md.distributions() if d.metadata["Name"]}}))
"""


def native_subdir():
    return {("Linux", "x86_64"): "linux-64", ("Linux", "aarch64"): "linux-aarch64", ("Windows", "amd64"): "win-64",
            ("Darwin", "arm64"): "osx-arm64"}.get(
                (platform.system(), platform.machine().lower()), "unsupported")


def child_env(temp, rcc):
    keep = ("PATH", "SystemRoot", "COMSPEC", "PATHEXT", "WINDIR", "PROCESSOR_ARCHITECTURE",
            "LANG", "LC_ALL", "SSL_CERT_FILE", "REQUESTS_CA_BUNDLE")
    env = {k: os.environ[k] for k in keep if os.environ.get(k)}
    for k in ("HOME", "USERPROFILE", "LOCALAPPDATA", "APPDATA", "XDG_CACHE_HOME",
              "UV_CACHE_DIR", "UV_PYTHON_INSTALL_DIR", "TMP", "TEMP", "TMPDIR"):
        path = temp / k.lower()
        path.mkdir()
        env[k] = str(path)
    home = str(temp / "rcc-home")
    env.update(ACTIONS_HOME=home, ROBOCORP_HOME=home, RCC_TRACKING_ALLOWED="false",
               ACTIONS_RUNTIME_RCC_BINARY=rcc, RC_WORKITEM_DB_PATH=str(temp / "queue.db"),
               PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1", NO_PROXY="127.0.0.1,localhost")
    return env


def spawn(args, cwd, env, output, errors):
    return subprocess.Popen(args, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                            stdout=output, stderr=errors, start_new_session=os.name != "nt",
                            creationflags=subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0)


def stop(process):
    if os.name == "nt":
        if process.poll() is None:
            subprocess.run(["taskkill", "/pid", str(process.pid), "/t", "/f"],
                           capture_output=True, timeout=25, check=False)
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGTERM)
        try:
            process.wait(timeout=5)
        except subprocess.TimeoutExpired:
            pass
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    process.wait(timeout=25)


def failure_hint(log):
    log.seek(0)
    evidence = log.read(2_000_000).decode("utf-8", "replace").lower()
    markers = {
        "cannot merge an explicit provider plan": "duplicate provider plan",
        "no space left": "local storage exhausted",
        "permission denied": "local permission denied",
        "already locked": "Runtime lock occupied",
        "address already in use": "port occupied",
        "keyerror: 'basic_text_actions'": "basic_text_actions missing from module registry",
        "no tests ran": "no tests collected",
        "no module named ": "missing Python module",
        "dependency solving": "dependency resolution",
        "certificate verify failed": "HTTPS certificate verification",
    }
    return next((f" ({label})" for marker, label in markers.items() if marker in evidence), "")


def command(args, cwd, env, stage, timeout=300, require_tests=False):
    # Logs may contain environment values. Keep them private and transient.
    with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as errors:
        proc = spawn(args, cwd, env, out, errors)
        try:
            result = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            stop(proc)
            raise ValueError(f"{stage} exceeded {timeout}s") from None
        if result:
            hint = failure_hint(errors) or failure_hint(out)
            raise ValueError(f"{stage} exited {result}{hint}")
        if require_tests:
            counts = []
            for stream in (out, errors):
                stream.seek(0)
                counts.extend(re.findall(rb"(?:Ran ([1-9][0-9]*) tests?\b|\b([1-9][0-9]*) passed\b)", stream.read(3_000_000)))
            require(bool(counts), f"{stage} produced no positive test count")
        out.seek(0)
        return out.read(3_000_000).decode("utf-8", "replace")


def rpc_client(port, token):
    opener = build_opener(ProxyHandler({}))
    def rpc(method, params):
        request_id = str(uuid.uuid4())
        params = {**params, "_meta": {"io.modelcontextprotocol/protocolVersion": PROTOCOL,
                                     "io.modelcontextprotocol/clientCapabilities": {}}}
        headers = {"Accept": "application/json", "Content-Type": "application/json",
                   "Authorization": "Bearer " + token, "Mcp-Protocol-Version": PROTOCOL,
                   "Mcp-Method": method, "X-Request-ID": request_id}
        if method in ("tools/call", "prompts/get"):
            headers["Mcp-Name"] = params["name"]
        if method == "resources/read":
            headers["Mcp-Name"] = params["uri"]
        body = {"jsonrpc": "2.0", "id": request_id, "method": method, "params": params}
        req = Request(f"http://127.0.0.1:{port}/mcp", json.dumps(body).encode(), headers)
        with opener.open(req, timeout=45) as reply:
            data = json.load(reply)
        require(data.get("id") == request_id and "result" in data, f"{method} protocol failure")
        return data["result"]
    return rpc


def serve(runtime, root, env, temp, name):
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
    token = secrets.token_urlsafe(32)
    args = [runtime, "start", "--address", "127.0.0.1", "--port", str(port),
            "--datadir", str(temp / "data"), f"--api-key={token}"]
    rpc = rpc_client(port, token)
    with tempfile.TemporaryFile() as log:
        proc = spawn(args, root, env, log, log)
        started = time.monotonic()
        try:
            while time.monotonic() - started < 300:
                if proc.poll() is not None:
                    raise ValueError(f"Runtime exited {proc.returncode} before discovery" + failure_hint(log))
                try:
                    rpc("server/discover", {})
                    break
                except HTTPError:
                    raise
                except (URLError, OSError):
                    time.sleep(.2)
            else:
                raise ValueError("Runtime discovery timed out")
            operations = exercise(name, rpc, root)
            if name == "advanced":
                worker = worker_environment(temp)
                script = Path(__file__).resolve().with_name("qualification_github.py")
                command([worker["PYTHON_EXE"], str(script)], root, {**env, **worker},
                        "synthetic GitHub provider journey", timeout=45)
                operations.append("commit lookup and issue creation with synthetic HTTP transport")
            return {"seconds_to_result": round(time.monotonic() - started, 3), "assertions": operations}
        finally:
            stop(proc)


def inventory(python, cwd, env):
    return json.loads(command([python, "-I", "-c", INVENTORY], cwd, env, "inventory", timeout=30))


def rcc_environment(rcc, manifest, env, dev=False):
    args = [rcc, "ht", "vars", "--json", "--no-retry-build"]
    if manifest.name == "conda.yaml":
        args.extend(["-r", str(manifest.with_name("robot.yaml"))])
    else:
        args.append(str(manifest))
    if dev:
        args.append("--devdeps")
    rows = json.loads(command(args, manifest.parent, env, "RCC developer environment"))
    variables = {item["key"]: item["value"] for item in rows}
    return {**env, **variables}


def worker_environment(temp):
    with contextlib.closing(sqlite3.connect((temp / "data/server.db").as_uri() + "?mode=ro", uri=True)) as db:
        worker = json.loads(db.execute("select env_json from action_package").fetchone()[0])
    require(Path(worker["CONDA_PREFIX"]).resolve().is_relative_to(temp),
            "worker environment outside qualification directory")
    return worker


def verified_pins(manifest, resolved):
    observed = {}
    for pin in pins(manifest.read_text(encoding="utf-8")):
        scope = "dev" if pin.section == "dev-dependencies" else "runtime"
        packages = resolved[scope]
        if pin.package == "python":
            value = packages["python"]
        else:
            entries = packages["conda" if pin.source == "conda-forge" else "python_distributions"]
            values = {canonicalize_name(k): v for k, v in entries.items()}
            value = values.get(pin.package)
        op = "==" if pin.operator == "=" else pin.operator
        require(value and SpecifierSet(op + pin.version).contains(value),
                f"{scope} {pin.package} differs from its declared constraint")
        observed[f"{scope}/{pin.package}"] = value
    return observed


def action_checks(manifest, name, env, temp, runtime, rcc, row):
    cwd = manifest.parent
    for phase in ("cold", "warm"):
        row["checks"][phase] = serve(runtime, cwd, env, temp, name)
    worker = worker_environment(temp)
    row["resolved"]["runtime"] = inventory(worker["PYTHON_EXE"], cwd, {**env, **worker})
    manifest_text = manifest.read_text(encoding="utf-8")
    if any(pin.section == "dev-dependencies" for pin in pins(manifest_text)):
        dev = rcc_environment(rcc, manifest, env, dev=True)
        row["resolved"]["dev"] = inventory(dev["PYTHON_EXE"], cwd, dev)
        row["validated_pins"] = verified_pins(manifest, row["resolved"])
    tasks = yaml.safe_load(manifest_text).get("dev-tasks", {})
    if "test" in tasks:
        command([runtime, "devenv", "--datadir", str(temp / "data"), "task", "test"],
                cwd, env, "declared Runtime test task", require_tests=True)
        row["checks"]["dev_tests"] = "passed"
    if "lint" in tasks:
        # Exercises rcc.dev-dependencies through the Runtime's own development environment.
        command([runtime, "devenv", "--datadir", str(temp / "data"), "task", "lint"],
                cwd, env, "declared Runtime lint task")
        row["checks"]["dev_lint"] = "passed"



def robot_checks(manifest, env, temp, rcc, row):
    cwd = manifest.parent
    for phase in ("cold", "warm"):
        start = time.monotonic()
        worker = rcc_environment(rcc, manifest, env)
        audit = temp / f"{phase}-audit.json"
        command([worker["PYTHON_EXE"], "maintain.py", "--root", str(cwd.parent),
                 "--manifest", "uv-native/package.yaml", "--only", "actions-core",
                 "--report", str(audit)], cwd, worker, "robot dry-run")
        report = json.loads(audit.read_text(encoding="utf-8"))
        require(report.get("blockers") == [] and "uv-native/package.yaml" in report.get("manifests", {}),
                "dry-run audit missing selected manifest or blocked")
        row["checks"][phase] = {"seconds_to_result": round(time.monotonic() - start, 3),
                                "assertions": ["RCC-resolved planner produced an audit"]}
    row["resolved"]["runtime"] = inventory(worker["PYTHON_EXE"], cwd, worker)
    command([worker["PYTHON_EXE"], "-m", "unittest", "discover", "-s", "tests", "-v"],
            cwd, worker, "maintenance robot tests", require_tests=True)
    row["checks"]["dev_tests"] = "passed"


def stage_source(root, rel, temp):
    """Copy only reviewed source, views, test code and manifests into scratch."""
    dest = temp / "checkout"
    directory = (root / rel).parent
    skip = {"__pycache__", "devdata", "output", "build", "dist", "venv", "node_modules"}
    asset_names = {"package.yaml", "robot.yaml", "conda.yaml", "policy.json", "pyproject.toml",
                   "canvas-resource.json", "canvas.html", "report.html"}
    for folder, dirs, files in os.walk(directory):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip
                   and not (Path(folder) / d).is_symlink()]
        for name in files:
            path = Path(folder) / name
            if name.startswith(".") or path.is_symlink():
                continue
            if path.suffix == ".py" or name in asset_names:
                target = dest / path.relative_to(root)
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(path, target)
    if rel == ROBOT:
        # The robot's tests read real template manifest shapes, and its live dry-run
        # uses uv-native as input. It needs their manifests only.
        for item in APPS:
            src = root / item
            if src.is_file() and src.resolve() == src:
                target = dest / item
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(src, target)
    return dest / rel


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--manifest", action="append", required=True)
    parser.add_argument("--report", required=True, type=Path)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    receipt = {"schema_version": 1, "platform": native_subdir(), "status": "blocked", "results": []}
    for rel in sorted(set(args.manifest)):
        row = {"manifest": rel, "status": "blocked", "checks": {}, "resolved": {}}
        receipt["results"].append(row)
        temp = None
        try:
            require(receipt["platform"] != "unsupported", "unsupported native runner")
            require(rel in APPS or rel == ROBOT, "manifest has no approved qualification recipe")
            manifest = (root / rel).resolve(strict=True)
            require(manifest == root / rel, "symlinked manifest or package directory")
            row["sha256"] = hashlib.sha256(manifest.read_bytes()).hexdigest()
            rcc = shutil.which(os.getenv("RCC_BINARY", "rcc"))
            runtime = shutil.which(os.getenv("ACTION_SERVER_BINARY", "action-server"))
            require(rcc and runtime, "required RCC or Runtime binary missing")
            with tempfile.TemporaryDirectory(prefix="template-qualification-") as folder:
                temp = Path(folder).resolve()
                env = child_env(temp, rcc)
                for tool, binary, expected in (("rcc", rcc, "v18.20.0"),
                                               ("runtime", runtime, "1.4.0")):
                    out = command([binary, "version"], temp, env, f"{tool} version", timeout=90)
                    require(expected in out.split(), f"unsupported {tool} version")
                    receipt[tool] = {"version": expected, "sha256": hashlib.sha256(Path(binary).read_bytes()).hexdigest()}
                manifest = stage_source(root, rel, temp)
                require(hashlib.sha256(manifest.read_bytes()).hexdigest() == row["sha256"],
                        "manifest changed while staging")
                if rel == ROBOT:
                    robot_checks(manifest, env, temp, rcc, row)
                else:
                    action_checks(manifest, APPS[rel], env, temp, runtime, rcc, row)
                row["validated_pins"] = verified_pins(manifest, row["resolved"])
            row["status"] = "passed"
        except (ValueError, KeyError, IndexError, OSError, sqlite3.Error, subprocess.SubprocessError) as exc:
            # Only messages generated by this runner can enter portable receipts.
            row["blocker"] = (str(exc) if type(exc) is ValueError else type(exc).__name__)
            if isinstance(exc, OSError):
                row["errno"] = exc.errno
                row["winerror"] = getattr(exc, "winerror", None)
                if exc.filename and temp is not None and Path(exc.filename).is_relative_to(temp):
                    row["failed_path"] = str(Path(exc.filename).relative_to(temp))
            print(f"{rel}: {row['blocker']}", file=sys.stderr, flush=True)
    if all(row["status"] == "passed" for row in receipt["results"]):
        receipt["status"] = "passed"
    args.report.parent.mkdir(parents=True, exist_ok=True)
    args.report.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return int(receipt["status"] != "passed")


if __name__ == "__main__":
    sys.exit(main())
