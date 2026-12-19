"""GitHub-hosted runner orchestration. Application checks belong to the RCC robot."""

import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import shutil
import subprocess
import sys
import time
import urllib.request
from urllib.parse import quote

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
TEMP = Path(os.environ["RUNNER_TEMP"]).resolve()
BUNDLE = TEMP / "candidate"
PINS = json.loads((HERE / "tools.json").read_text())
OWN_ENV = "maintenance-robot/conda.yaml"
RCC_TAG = "v18.20.0"
# Runtime 1.4.0 publishes Linux x64, Linux ARM64 and Windows x64 executables only; macOS is paused.
RUNTIME_TAG = "actions-runtime-1.4.0"
RELEASES = {"rcc": f"rcc/releases/download/{RCC_TAG}",
            "action-server": f"actions/releases/download/{RUNTIME_TAG}"}


def require(condition, message):
    if not condition:
        raise SystemExit(message)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def output(key, value):
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
        print(f"{key}={value}", file=file)


def install(target):
    systems = {("Linux", "x86_64"): "linux-64", ("Linux", "aarch64"): "linux-aarch64", ("Darwin", "arm64"): "osx-arm64",
               ("Windows", "amd64"): "win-64"}
    require(systems.get((platform.system(), platform.machine().lower())) == target,
            "Hosted runner architecture disagrees with the release selection")
    tools = TEMP / "release-tools"
    tools.mkdir()
    for command, (asset, expected_hash) in PINS[target].items():
        path = tools / (command + (".exe" if os.name == "nt" else ""))
        url = f"https://github.com/joshyorko/{RELEASES[command]}/{asset}"
        for attempt in range(3):
            try:
                with urllib.request.urlopen(url, timeout=45) as response, path.open("wb") as dest:
                    while chunk := response.read(1024 * 1024):
                        require(dest.tell() + len(chunk) <= 256 * 1024**2, "Download exceeds size limit")
                        dest.write(chunk)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 ** attempt)
        require(sha(path) == expected_hash, f"Release digest mismatch for {asset}")
        path.chmod(0o755)
    with open(os.environ["GITHUB_PATH"], "a", encoding="utf-8") as file:
        print(tools, file=file)
    with open(os.environ["GITHUB_ENV"], "a", encoding="utf-8") as file:
        print(f"ROBOCORP_HOME={TEMP / 'robot-home'}", file=file)
        print(f"ACTIONS_HOME={TEMP / 'actions-home'}", file=file)
        for name, variable in (("rcc", "RCC_BINARY"), ("action-server", "ACTION_SERVER_BINARY")):
            print(f"{variable}={tools / (name + ('.exe' if os.name == 'nt' else ''))}", file=file)
        print(f"ACTIONS_RUNTIME_RCC_BINARY={tools / ('rcc.exe' if os.name == 'nt' else 'rcc')}", file=file)


def verify_release_policy():
    """Verify exact pinned releases without treating newer releases as failures."""
    for repo, tag, command in (("rcc", RCC_TAG, "rcc"), ("actions", RUNTIME_TAG, "action-server")):
        url = f"https://api.github.com/repos/joshyorko/{repo}/releases/tags/{quote(tag, safe='')}"
        with urllib.request.urlopen(url, timeout=30) as stream:
            release = json.load(stream)
        require(release["tag_name"] == tag, f"Review compatibility and tool pins for new {repo} release")
        assets = {a["name"]: a["digest"] for a in release["assets"]}
        for platform_pins in PINS.values():
            asset, expected = platform_pins[command]
            require(assets.get(asset) == "sha256:" + expected, f"Release asset mismatch for {asset}")


def make_plan():
    verify_release_policy()
    BUNDLE.mkdir()
    (BUNDLE / "source").write_text(os.environ["GITHUB_SHA"], encoding="ascii")
    command = ["rcc", "task", "script", "-r", str(ROOT / "maintenance-robot/robot.yaml"), "--silent",
               "--", "python", str(ROOT / "maintenance-robot/maintain.py"),
               "--root", str(ROOT), "--report", str(BUNDLE / "audit.json"),
               "--stage", str(BUNDLE / "manifests")]
    only = os.environ.get("ONLY_PACKAGE", "")
    if only:
        require(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]{0,99}", only), "Invalid package selector")
        command += ["--only", only]
    manifest = os.environ.get("ONLY_MANIFEST", "")
    if manifest:
        require(manifest in load(ROOT / "maintenance-robot/policy.json")["manifests"],
                "Manifest outside maintenance policy")
        command += ["--manifest", manifest]
    subprocess.run(command, check=True, timeout=3000)
    report = load(BUNDLE / "audit.json")
    require(report["schema_version"] == 1 and not report["blockers"], "Audit has blockers")
    require(set(report["platforms"]) == set(PINS), "Policy and native qualification targets differ")
    output("changed", str(bool(report["changes"])).lower())


def stage():
    require((BUNDLE / "source").read_text() == os.environ["GITHUB_SHA"], "Checkout mismatch")
    report = load(BUNDLE / "audit.json")
    require(report["schema_version"] == 1 and not report["blockers"], "Invalid or blocked plan")
    names = sorted({change["manifest"] for change in report["changes"]})
    require(names, "No candidate to promote")
    for name in names:
        rel = PurePosixPath(name)
        require(all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9._-]*", part) for part in rel.parts)
                and rel.as_posix() == name and (rel.name == "package.yaml" or name == OWN_ENV),
                "Candidate contains an unexpected path")
        dest = ROOT / rel
        src = BUNDLE / "manifests" / rel
        require(dest.resolve() == dest and src.resolve() == src, "Candidate contains a link")
        subprocess.run(["git", "ls-files", "--error-unmatch", "--", name], cwd=ROOT,
                       stdout=subprocess.DEVNULL, check=True)
        pins = report["manifests"][name]
        require(sha(dest) == pins["source_sha256"] and sha(src) == pins["candidate_sha256"],
                f"Manifest bytes disagree with the audit: {name}")
    for name in names:
        shutil.copyfile(BUNDLE / "manifests" / name, ROOT / name)
    return names


def qualify(target):
    names = sorted(set(stage()) | {OWN_ENV})
    subprocess.run(["rcc", "run", "-r", str(ROOT / "maintenance-robot/robot.yaml"), "-t", "sdk-gate", "--silent"], check=True, timeout=600)
    report = TEMP / f"receipt-{target}.json"
    command = ["rcc", "task", "script", "-r", str(ROOT / "maintenance-robot/robot.yaml"), "--silent",
               "--", "python", str(ROOT / "maintenance-robot/qualify.py"), "--root", str(ROOT),
               "--report", str(report)]
    for name in names:
        command.extend(("--manifest", name))
    subprocess.run(command, cwd=ROOT, check=True, timeout=85 * 60)
    check_receipt(report, target, names)


def check_receipt(path, target, names):
    info = load(path)
    require(info["schema_version"] == 1 and info["status"] == "passed"
            and info["platform"] == target, f"Missing passing native receipt for {target}")
    for role, name in (("rcc", "rcc"), ("runtime", "action-server")):
        require(info[role]["sha256"] == PINS[target][name][1], f"Unqualified {role} binary for {target}")
    observed = {}
    for result in info["results"]:
        require(result["status"] == "passed" and all(result["checks"].get(phase, {}).get("assertions") for phase in ("cold", "warm"))
                and result.get("resolved", {}).get("runtime"),
                f"Missing behavioral evidence for {result['manifest']}")
        require(result["manifest"] not in observed, "Duplicate qualification record")
        if result["manifest"] != OWN_ENV:
            pins = result["validated_pins"]
            require(bool(pins.get("runtime/actions-core")), "Missing worker Core version")
            require(result["resolved"]["runtime"]["python_distributions"].get("actions-core") == pins["runtime/actions-core"],
                    "Worker Core inventory differs from the validated pin")
            if result["manifest"] == "workflow-producer-consumer/package.yaml":
                require(bool(pins.get("runtime/actions-work-items")), "Missing worker Work Items version")
        observed[result["manifest"]] = result["sha256"]
    expected = {name: sha(ROOT / name) for name in names}
    require(observed == expected, f"Qualified manifest set or digest changed for {target}")


def propose():
    names = stage()
    measured = sorted(set(names) | {OWN_ENV})
    for target in PINS:
        check_receipt(TEMP / "receipts" / f"receipt-{target}.json", target, measured)
    changed = subprocess.check_output(["git", "diff", "--name-only", "-z"], cwd=ROOT)
    require(sorted(os.fsdecode(changed).strip("\0").split("\0")) == names,
            "Worktree includes an unexpected change")
    require(not subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard"], cwd=ROOT),
            "Untracked files in promotion checkout")
    run = f"{os.environ['GITHUB_SERVER_URL']}/{os.environ['GITHUB_REPOSITORY']}/actions/runs/{os.environ['GITHUB_RUN_ID']}"
    changes = load(BUNDLE / "audit.json")["changes"]
    body = ["## Why", "", "Refresh the qualified template environment pins.", "",
            "## What changed", "", f"The semantic audit selected {len(changes)} pin changes across {len(names)} manifests.",
            "The Files changed tab shows the exact old and new pins.", "", "## Verification", "",
            f"All {len(PINS)} native jobs passed the behavioral checks for the candidate bytes and the maintenance robot.",
            f"The audit, platform receipts, resolved versions and timings are attached to [the workflow run]({run}).",
            "", "The audit and qualification recorded zero blockers. Runtime 1.4.0 publishes no macOS binary."]
    (TEMP / "maintenance-pr.md").write_text("\n".join(body) + "\n", encoding="utf-8")
    with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as file:
        print("paths<<MAINTENANCE_PATHS", *names, "MAINTENANCE_PATHS", sep="\n", file=file)


if __name__ == "__main__":
    {"install": install, "plan": make_plan, "qualify": qualify, "propose": propose}[sys.argv[1]](*sys.argv[2:])
