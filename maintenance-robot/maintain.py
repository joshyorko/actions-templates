"""Plan dependency updates and optionally stage changed manifests for qualification."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from shutil import rmtree

import yaml
from packaging.specifiers import SpecifierSet
from packaging.version import Version

from indexes import offerings, same_family
from manifests import manifest_root, patched, pins, provider_layers


HERE = Path(__file__).resolve().parent
SKIP_DIRS = {"output", "node_modules", "dist", "build", "venv", "__pycache__", "devdata",
             "holotree", "hololib"}
POLICY = json.loads((HERE / "policy.json").read_text())


def sha(data):
    return hashlib.sha256(data).hexdigest()


def discover(root):
    paths = []
    for directory, children, files in os.walk(root):
        children[:] = sorted(d for d in children if not d.startswith(".") and d not in SKIP_DIRS)
        if "package.yaml" in files:
            paths.append((Path(directory) / "package.yaml").relative_to(root).as_posix())
    if (root / "maintenance-robot/conda.yaml").is_file():
        paths.append("maintenance-robot/conda.yaml")
    if not paths or len(paths) > 64:
        raise ValueError("expected between 1 and 64 manifests")
    return sorted(paths)


def plan(root, selected, only, lookup=offerings):
    groups = {name: group for group, names in POLICY["groups"].items() for name in names}
    if only and only not in groups:
        raise ValueError("package is outside the repository maintenance policy")
    manifests = discover(root)
    if selected and set(selected) - set(manifests):
        raise ValueError("requested manifest was not discovered")
    report = {"schema_version": 1, "as_of": datetime.now(timezone.utc).date().isoformat(),
              "platforms": POLICY["platforms"], "inventory": [], "manifests": {},
              "changes": [], "blockers": [], "rcc_version": POLICY["rcc_version"], "provider_tools": {}}
    staged = {}
    target_platforms = set(POLICY["platforms"])
    for name in (sorted(set(selected)) if selected else manifests):
        try:
            path = root / name
            if path.is_symlink() or path.stat().st_size > 262144:
                raise ValueError("symlinked or oversized manifest")
            data = path.read_bytes()
            text = data.decode("utf-8")
            root_node = manifest_root(text)
            if ("rcc" in root_node and path.name == "package.yaml"
                    and getattr(root_node.get("spec-version"), "value", None) != "v2"):
                raise ValueError("Actions provider plans require spec-version v2")
            report["provider_tools"][name] = provider_layers(text, root_node, POLICY["provider_defaults"])
            entries = pins(text, root_node)
            python = next((p.version for p in entries if p.package == "python"), None)
            if not python:
                raise ValueError("no pinned Python to qualify")
            edits = []
            for pin in entries:
                group = groups.get(pin.package)
                row = {"manifest": name, "section": pin.section, "provider": pin.source,
                       "package": pin.package, "group": group, "operator": pin.operator,
                       "declared": pin.version, "qualified_pin": None, "candidate": None,
                       "latest_stable": None, "status": "blocked"}
                report["inventory"].append(row)
                if only and group != groups[only]:
                    row.update(status="unselected", reason="outside selected update group")
                    continue
                if name not in POLICY["manifests"] or not group:
                    row["reason"] = "manifest or package outside explicit update allowlist"
                    report["blockers"].append(f"{name} {pin.package}: {row['reason']}")
                    continue
                try:
                    url, available = lookup(pin.source, pin.package, python, POLICY["provider_defaults"]["uv-runtime"])
                    versions = sorted(available, key=Version, reverse=True)
                    row.update(index=url, latest_stable=versions[0],
                               declared_platforms=sorted(target_platforms & set(available.get(pin.version, ()))))
                    if pin.operator not in ("=", "=="):
                        constraint = SpecifierSet(pin.operator + pin.version)
                        eligible = next((v for v in versions if constraint.contains(v) and
                                         target_platforms <= set(available[v])), None)
                        if not eligible:
                            raise ValueError("no stable four-platform offering satisfies the existing range")
                        row.update(status="constraint-preserved", latest_satisfying=eligible,
                                   reason="range remains owned by the manifest")
                        continue
                    qualified_family = [v for v in versions if same_family(v, pin.version, pin.package)
                                        and Version(v) >= Version(pin.version)
                                        and target_platforms <= set(available[v])]
                    if not qualified_family:
                        raise ValueError("no eligible non-downgrade with artifacts on all target platforms")
                    candidate = qualified_family[0]
                    row.update(candidate=candidate, candidate_platforms=sorted(target_platforms),
                               qualification="native application execution required")
                    if Version(candidate) > Version(pin.version):
                        edits.append((pin, candidate))
                        report["changes"].append({"manifest": name, "section": pin.section, "group": group,
                                                  "package": pin.package, "old": pin.version, "new": candidate})
                        row.update(status="candidate", reason="eligible update awaits behavior tests")
                    else:
                        row.update(status="current", reason="highest eligible pin in supported family")
                    if Version(candidate) < Version(versions[0]):
                        row["selection_policy"] = "preserve major, Python minor, and pre-1.0 minor; require four native artifact sets"
                except (ValueError, KeyError) as exc:
                    # Keep report content independent of raw package metadata or URLs with credentials.
                    row["reason"] = str(exc) if type(exc) is ValueError else "malformed package metadata"
                    report["blockers"].append(f"{name} {pin.package}: {row['reason']}")
            new = patched(text, edits).encode()
            report["manifests"][name] = {"source_sha256": sha(data), "candidate_sha256": sha(new)}
            if edits:
                staged[name] = new
        except (ValueError, KeyError, TypeError, yaml.YAMLError, OSError) as exc:
            detail = str(exc) if type(exc) is ValueError else "malformed or unreadable manifest"
            report["blockers"].append(f"{name}: {detail}")
    return report, staged


def attach_receipts(report, paths):
    """Add observed native pins without changing candidate selection or stage bytes."""
    if len(paths) > 64:
        raise ValueError("at most 64 qualification receipts")
    observed = {}
    for path in paths:
        if path.stat().st_size > 2 * 1024 * 1024:
            raise ValueError("qualification receipt is too large")
        receipt = json.loads(path.read_bytes())
        if receipt.get("schema_version") != 1 or receipt.get("platform") not in report["platforms"]:
            raise ValueError("unrecognized qualification receipt")
        for result in receipt["results"]:
            name = result["manifest"]
            digests = report["manifests"].get(name, {})
            if result["status"] != "passed" or result["sha256"] not in digests.values():
                continue
            if not all(result.get("checks", {}).get(phase, {}).get("assertions") for phase in ("cold", "warm")):
                continue
            for key, value in result.get("validated_pins", {}).items():
                version = str(Version(value))
                platforms = observed.setdefault((name, key), {}).setdefault(result["sha256"], {})
                platforms.setdefault(receipt["platform"], set()).add(version)
    for row in report["inventory"]:
        scope = "dev" if row["section"] == "dev-dependencies" else "runtime"
        digests = observed.get((row["manifest"], f"{scope}/{row['package']}"), {})
        common = set()
        for digest, native in digests.items():
            row.setdefault("qualified_by_digest", {})[digest] = {p: max(v, key=Version) for p, v in native.items()}
            if set(native) == set(report["platforms"]):
                common.update(set.intersection(*native.values()))
        if common:
            row["qualified_pin"] = max(common, key=Version)


def publish_stage(path, root, staged):
    path = path.absolute()
    if path.resolve().is_relative_to(root.resolve()) or path.is_symlink():
        raise ValueError("stage must be a new path outside the source checkout")
    if path.exists():
        members = list(path.rglob("*")) if path.is_dir() else []
        expected = set(staged)
        actual = {item.relative_to(path).as_posix() for item in members if item.is_file()}
        if (path.is_dir() and not any(item.is_symlink() for item in members) and actual == expected
                and all((path / name).read_bytes() == data for name, data in staged.items())):
            return
        raise ValueError("existing stage differs from this plan")
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=path.parent, prefix=".manifest-stage-"))
    try:
        for name, data in staged.items():
            dest = tmp / name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        tmp.rename(path)
    finally:
        if tmp.exists():
            rmtree(tmp)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=HERE.parent)
    parser.add_argument("--report", type=Path, default=os.environ.get("MAINTENANCE_REPORT", HERE / "output/audit.json"))
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--manifest", action="append")
    parser.add_argument("--receipt", type=Path, action="append", default=[], help="trusted native qualification JSON")
    parser.add_argument("--only", help="select the coupled update group containing this package")
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    destination = args.report.resolve()
    if destination.suffix != ".json" or (destination.is_relative_to(root) and not destination.is_relative_to(root / "maintenance-robot/output")):
        parser.error("write reports outside the checkout or under maintenance-robot/output")
    try:
        report, staged = plan(root, args.manifest, args.only)
        attach_receipts(report, args.receipt)
        if args.stage and not report["blockers"]:
            publish_stage(args.stage, root, staged)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False, mode="w", encoding="utf-8") as output:
        json.dump(report, output, indent=2)
        output.write("\n")
    os.replace(output.name, destination)
    print(f"{len(report['manifests'])} manifests, {len(report['changes'])} candidate edits, "
          f"{len(report['blockers'])} blockers. Report at {destination}")
    return int(bool(report["blockers"]))


if __name__ == "__main__":
    sys.exit(main())
