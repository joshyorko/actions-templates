"""Exercise the released Runtime 1.4.0 CLI against an isolated local catalog fixture.

The fixture uses the exact generated Runtime wire catalog and release archives.
A loopback TLS proxy serves the immutable GitHub release URLs because this
repository does not publish candidate assets during pull-request verification.
The catalog digest is computed independently of the stock CLI and supplied on
the command line.
"""

from __future__ import annotations

import argparse
from contextlib import closing
import hashlib
import http.server
import json
import os
from pathlib import Path
import re
import secrets
import socket
import sqlite3
import ssl
import subprocess
import sys
import threading
import time
from urllib.error import URLError
from urllib.parse import urlsplit
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from distribution.release_catalog import build_release  # noqa: E402

sys.path.insert(0, str(ROOT / "maintenance-robot"))
from qualify import child_env, inventory, rpc_client, spawn, stop  # noqa: E402
from qualification_cases import require  # noqa: E402


class GithubFixtureProxy(http.server.BaseHTTPRequestHandler):
    """Locally terminate TLS for the exact public GitHub release URLs in tests."""

    assets: dict[str, bytes] = {}
    requests: list[str] = []
    tls_context: ssl.SSLContext

    def do_CONNECT(self):
        if self.path != "github.com:443":
            self.send_error(403)
            return
        self.send_response(200, "Connection Established")
        self.end_headers()
        self.wfile.flush()
        try:
            connection = self.tls_context.wrap_socket(self.connection, server_side=True)
            request = bytearray()
            while b"\r\n\r\n" not in request and len(request) <= 64 * 1024:
                chunk = connection.recv(8192)
                if not chunk:
                    return
                request.extend(chunk)
            first_line = bytes(request).split(b"\r\n", 1)[0].decode("ascii")
            method, target, _version = first_line.split(" ", 2)
            path = urlsplit(target).path
            prefix = "/joshyorko/actions-templates/releases/download/"
            name = path.rsplit("/", 1)[-1]
            data = self.assets.get(name) if method == "GET" and path.startswith(prefix) else None
            self.requests.append(name)
            if data is None:
                payload = b"Not Found\n"
                status = b"404 Not Found"
                content_type = b"text/plain"
            else:
                payload = data
                status = b"200 OK"
                content_type = b"application/zip" if name.endswith(".zip") else b"application/json"
            headers = (
                b"HTTP/1.1 " + status + b"\r\nContent-Type: " + content_type
                + b"\r\nContent-Length: " + str(len(payload)).encode("ascii")
                + b"\r\nConnection: close\r\n\r\n"
            )
            connection.sendall(headers + payload)
            connection.close()
        except (OSError, ssl.SSLError, ValueError):
            return

    def log_message(self, _format, *_args):
        pass


def run(argv: list[str], cwd: Path, env: dict[str, str], label: str, timeout: int = 300) -> subprocess.CompletedProcess[str]:
    result = subprocess.run(argv, cwd=cwd, env=env, text=True, capture_output=True, timeout=timeout)
    if result.returncode:
        raise RuntimeError(f"{label} failed ({result.returncode}): {result.stdout}\n{result.stderr}")
    return result


def main(
    runtime: Path,
    rcc: Path,
    output: Path,
    release_tag: str = "templates-v0.2.0",
    revision: int = 1,
    expected_assets: Path | None = None,
) -> dict:
    runtime = runtime.resolve(strict=True)
    rcc = rcc.resolve(strict=True)
    output = output.resolve()
    require(output != ROOT and not output.is_relative_to(ROOT), "Acceptance output must be outside the checkout")
    require(not output.exists() or (output.is_dir() and not any(output.iterdir())),
            "Acceptance output must be new or empty")
    output.mkdir(parents=True, exist_ok=True)

    git_sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    release_dir = output / "release-assets"
    candidate = build_release(ROOT, release_dir, release_tag, revision, git_sha)
    catalog_bytes = (release_dir / "catalog.json").read_bytes()
    trusted_digest = (release_dir / "catalog.sha256").read_text(encoding="ascii").strip()
    require(re.fullmatch(r"[0-9a-f]{64}", trusted_digest) is not None
            and hashlib.sha256(catalog_bytes).hexdigest() == trusted_digest,
            "Separately supplied catalog.sha256 does not match the generated catalog")
    if expected_assets is not None:
        expected_assets = expected_assets.resolve(strict=True)
        expected_names = sorted(path.name for path in expected_assets.iterdir() if path.is_file())
        actual_names = sorted(candidate["assets"])
        require(expected_names == actual_names, "Release asset inventory differs from the stock CLI candidate")
        for name in actual_names:
            require((expected_assets / name).read_bytes() == (release_dir / name).read_bytes(),
                    f"Stock CLI candidate differs from release asset {name}")
    catalog = json.loads(catalog_bytes)
    archive_bytes = {name: (release_dir / name).read_bytes() for name in candidate["assets"] if name.endswith(".zip")}

    # Keep the exact GitHub release URLs in the catalog. A loopback HTTPS proxy
    # serves the candidate bytes for those URLs without publishing anything.
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        proxy_port = sock.getsockname()[1]
    tls_dir = output / "fixture-tls"
    tls_dir.mkdir()
    cert = tls_dir / "github-fixture.pem"
    key = tls_dir / "github-fixture-key.pem"
    subprocess.run([
        "openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-days", "1",
        "-keyout", str(key), "-out", str(cert), "-subj", "/CN=github.com",
        "-addext", "subjectAltName=DNS:github.com",
    ], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=30)
    tls_context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    tls_context.load_cert_chain(certfile=str(cert), keyfile=str(key))
    GithubFixtureProxy.tls_context = tls_context
    GithubFixtureProxy.assets = {**archive_bytes, "catalog.json": (release_dir / "catalog.json").read_bytes()}
    GithubFixtureProxy.requests = []
    server = http.server.ThreadingHTTPServer(("127.0.0.1", proxy_port), GithubFixtureProxy)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()

    cli_home = output / "cli-home"
    config_home = output / "config"
    actions_home = output / "actions-home"
    robo_home = output / "robocorp-home"
    for folder in (cli_home, config_home, actions_home, robo_home):
        folder.mkdir(parents=True, exist_ok=True)
    env = child_env(output, rcc)
    env.update({
        "HOME": str(cli_home),
        "XDG_CONFIG_HOME": str(config_home),
        "ACTIONS_HOME": str(actions_home),
        "ROBOCORP_HOME": str(robo_home),
        "RCC_HOME": str(robo_home),
        "ACTIONS_RUNTIME_RCC_BINARY": str(rcc),
        "RCC_BINARY": str(rcc),
        "RCC_TRACKING_ALLOWED": "false",
    })

    receipt = {
        "schema_version": 1,
        "runtime": {"version": "1.4.0", "sha256": hashlib.sha256(runtime.read_bytes()).hexdigest()},
        "rcc": {"version": "18.20.0", "sha256": hashlib.sha256(rcc.read_bytes()).hexdigest()},
        "release_tag": candidate["release_tag"],
        "source_commit": git_sha,
        "release_catalog_sha256": candidate["catalog_sha256"],
        "catalog_sha256_trusted_independently": trusted_digest,
        "templates": {},
        "refresh": {},
        "runs": {},
    }
    try:
        version = run([str(runtime), "version"], output, env, "Runtime version").stdout.strip()
        require("1.4.0" in version.split(), f"Unexpected stock Runtime version: {version}")
        catalog_url = f"https://github.com/joshyorko/actions-templates/releases/download/{candidate['release_tag']}/catalog.json"
        catalog_env = {**env, "HTTPS_PROXY": f"http://127.0.0.1:{proxy_port}",
                       "REQUESTS_CA_BUNDLE": str(cert)}

        # A bad independently supplied digest must be rejected before the
        # catalog or any archives enter the user's isolated cache.
        bad = subprocess.run(
            [str(runtime), "templates", "refresh", "--catalog-url", catalog_url,
             "--catalog-sha256", "0" * 64], cwd=output, env=catalog_env, text=True,
            capture_output=True, timeout=180,
        )
        require(bad.returncode != 0, "Runtime accepted a catalog with the wrong trusted digest")
        receipt["refresh"]["bad_digest_rejected"] = True
        empty = json.loads(run([str(runtime), "templates", "list", "--json"], output, env,
                               "empty template listing").stdout)
        require("settlement-check" not in json.dumps(empty) and "csv-import-preflight" not in json.dumps(empty),
                "Bad-digest refresh left candidate templates in the cache")

        refreshed = run(
            [str(runtime), "templates", "refresh", "--catalog-url", catalog_url,
             "--catalog-sha256", trusted_digest], output, catalog_env,
            "verified catalog refresh", timeout=300,
        )
        listed = json.loads(run([str(runtime), "templates", "list", "--json"], output, env,
                                "verified template listing").stdout)
        listing_text = json.dumps(listed)
        for template_id, entry in catalog["templates"].items():
            require(template_id in listing_text and entry["version"] in listing_text,
                    f"Verified catalog list omitted {template_id}@{entry['version']}")
            archive_name = f"{template_id}-{entry['version']}.zip"
            with ZipFile(release_dir / archive_name) as archive:
                require(archive.namelist() == sorted(entry["files"]),
                        f"Generated archive inventory differs for {template_id}")
            receipt["templates"][template_id] = {
                "version": entry["version"],
                "archive_sha256": entry["sha256"],
                "archive_size": entry["size"],
                "files": entry["files"],
            }
        receipt["refresh"]["valid_catalog"] = "passed"
        receipt["refresh"]["listing"] = listed
        receipt["refresh"]["output"] = refreshed.stdout.strip()
        receipt["refresh"]["archive_downloads"] = sorted(name for name in GithubFixtureProxy.requests if name.endswith(".zip"))
        require(len(receipt["refresh"]["archive_downloads"]) == 2,
                "Runtime did not fetch both independently digest-pinned archives")
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)

    # With the fixture server stopped, offline scaffolding proves the CLI uses
    # its previously verified catalog/archive cache rather than the network.
    projects = output / "projects"
    projects.mkdir()
    for template_id, entry in catalog["templates"].items():
        project = projects / template_id
        run([str(runtime), "new", "--name", str(project), "--template", template_id,
             "--template-version", entry["version"], "--offline"], output, env,
            f"offline scaffold {template_id}", timeout=180)
        for filename in entry["files"]:
            require((project / filename).is_file(), f"Offline scaffold is missing {template_id}/{filename}")
        receipt["templates"][template_id]["scaffold"] = "offline-passed"

        tests = run([str(runtime), "devenv", "--datadir", str(output / "datadir" / template_id),
                     "task", "test"], project, env, f"Runtime test task {template_id}", timeout=900)
        receipt["templates"][template_id]["test_task"] = "passed"
        receipt["templates"][template_id]["test_output"] = tests.stdout[-4000:]

    # Exercise both Actions in the stock Runtime using synthetic data.
    port = _free_port()
    token = secrets.token_hex(32)
    rpc = rpc_client(port, token)
    log_path = output / "runtime.log"
    with log_path.open("w+b") as log:
        proc = spawn(
            [str(runtime), "start", "--dir", str(projects / "csv-import-preflight"),
             "--dir", str(projects / "settlement-check"), "--datadir", str(output / "runtime-data"),
             "--address", "127.0.0.1", "--port", str(port), "--api-key", token,
             "--mcp-catalog-mode", "full"], output, env, log, log,
        )
        try:
            deadline = time.monotonic() + 240
            while time.monotonic() < deadline:
                require(proc.poll() is None, "Runtime exited before application discovery")
                try:
                    rpc("server/discover", {})
                    break
                except URLError:
                    time.sleep(0.4)
            else:
                raise RuntimeError("Runtime did not become ready")

            listed = rpc("tools/list", {})
            names = {tool["name"] for tool in listed["tools"]}
            require({"check_import", "reconcile_settlement"}.issubset(names),
                    "Runtime did not expose both application actions")
            result = rpc("tools/call", {"name": "check_import", "arguments": {
                "batch": {"csv_text": "reference,amount\nINV-7,34.25", "rules": {
                    "key_column": "reference", "required_columns": ["amount"]}},
            }})
            require(not result.get("isError"), "CSV Import Preflight action returned an error")
            body = _structured(result)
            require(body.get("ready") == 1 and body.get("exceptions") == [],
                    "CSV Import Preflight synthetic sample was not accepted")
            preflight_body = body

            result = rpc("tools/call", {"name": "reconcile_settlement", "arguments": {
                "ledger_csv": "reference,amount\nINV-7,34.25",
                "settlement_csv": "reference,amount\nINV-7,30.00",
            }})
            require(not result.get("isError"), "Settlement Check action returned an error")
            body = _structured(result)
            require(body.get("difference_cents") == -425,
                    "Settlement Check synthetic discrepancy did not match the expected result")
            receipt["runs"] = {
                "csv-import-preflight": {"status": "passed", "ready": preflight_body["ready"],
                                         "exceptions": len(preflight_body["exceptions"])},
                "settlement-check": {"status": "passed", "difference_cents": -425},
                "catalog_mode": "full",
            }
        finally:
            stop(proc)

    with closing(sqlite3.connect((output / "runtime-data/server.db").as_uri() + "?mode=ro", uri=True)) as db:
        workers = {}
        for name, raw in db.execute("select name, env_json from action_package"):
            worker = json.loads(raw)
            require(Path(worker["CONDA_PREFIX"]).resolve().is_relative_to(output),
                    "Action worker environment escaped isolated acceptance state")
            packages = inventory(worker["PYTHON_EXE"], output, {**env, **worker})
            core = packages["python_distributions"]["actions-core"]
            require(core == "1.1.2", f"Worker SDK did not resolve Actions Core 1.1.2: {core}")
            workers[name] = {"core": core, "python": packages["python"]}
        require(len(workers) == 2, "Expected exactly two isolated application workers")
        receipt["workers"] = workers

    receipt["status"] = "passed"
    receipt_path = output / "stock-cli-verification.json"
    receipt_path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return receipt


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _structured(response: dict) -> dict:
    if "structuredContent" in response:
        value = response["structuredContent"]
        return value.get("result", value)
    return json.loads(response["content"][0]["text"])


def cli() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime", type=Path, required=True)
    parser.add_argument("--rcc", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--release-tag", default="templates-v0.2.0")
    parser.add_argument("--revision", type=int, default=1)
    parser.add_argument("--expected-assets", type=Path)
    args = parser.parse_args()
    try:
        result = main(args.runtime, args.rcc, args.output, args.release_tag,
                      args.revision, args.expected_assets)
    except (OSError, RuntimeError, ValueError, sqlite3.Error, subprocess.SubprocessError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    cli()
