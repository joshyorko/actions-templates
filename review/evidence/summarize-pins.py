#!/usr/bin/env python3
"""Join the dated audit to digest-matched Linux application receipts."""
import json
from pathlib import Path

EVIDENCE = Path(__file__).resolve().parent
REVIEW = EVIDENCE.parent
PROJECT = REVIEW.parent
ROBOT = PROJECT / "maintenance-robot/evidence"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def link(path):
    import os
    return os.path.relpath(path, REVIEW)


def observations():
    data = {}
    files = [*EVIDENCE.glob("maintenance-qualification-*.json"),
             *ROBOT.glob("candidate-*.json"), EVIDENCE/"workflow-linux/native.json"]
    for file in files:
        doc = load(file)
        if doc.get("platform") != "linux-64":
            continue
        for result in doc.get("results", []):
            if not result.get("sha256"):
                continue
            key = (result["manifest"], result["sha256"])
            data.setdefault(key, []).append((result, file))
    return data


def select(rows, manifest, digest):
    matches = rows.get((manifest, digest), [])
    # Prefer completed behavior, then the most specific recorded failure.
    return max(matches, key=lambda item: (item[0]["status"] == "passed",
                                           len(item[0].get("blocker", "")), item[1].name),
               default=(None, None))


def resolved(item, name, scope):
    if item is None or item["status"] != "passed":
        return "—"
    return item.get("validated_pins", {}).get(f"{scope}/{name}", "—")


def main():
    audit_file = ROBOT / "audit-2026-12-02-shorthand.json"
    audit = load(audit_file)
    observed = observations()
    partial = load(EVIDENCE/"maintenance-qualification-plan.json")
    lines = ["# Dependency qualification on Linux x86-64", "",
        f"Audit date {audit['as_of']}. Each result below is joined by manifest path and SHA-256. "
        "A passing row requires application behavior on an actual worker. A dash means a qualifying receipt is absent. "
        "A blocked combination may have resolved and run part of its journey. Its receipt records those observations.", "",
        f"[Authoritative indexes and per-platform availability]({link(audit_file)}) · "
        "[Native CI gates](maintenance-workflow.md) · [Transitive HTTP helper](evidence/http-helper.json)", "",
        "| Manifest | Original or current bytes | Complete planned update |", "|---|---|---|"]
    detail = []
    for name, ids in audit["manifests"].items():
        baseline, bp = select(observed,name,ids["source_sha256"])
        candidate, cp = select(observed,name,ids["candidate_sha256"])
        def status(row, path):
            if row is None:
                return "No native receipt"
            description = row["status"]
            if row.get("blocker"):
                description += " · " + row["blocker"].replace("|","/")
            return f"[{description}]({link(path)})"
        candidate_label = "Same bytes" if ids["source_sha256"] == ids["candidate_sha256"] else status(candidate,cp)
        lines.append(f"| `{name}` | {status(baseline,bp)} | {candidate_label} |")
        detail.extend(["", f"### {name}", "",
            "| Section and provider | Dependency | Declared | Index latest stable | Selected | Qualified on original | Qualified on selected |",
            "|---|---|---|---|---|---|---|"])
        for entry in audit["inventory"]:
            if entry["manifest"] != name:
                continue
            pkg = entry["package"]
            scope = "dev" if entry["section"] == "dev-dependencies" else "runtime"
            detail.append(f"| {scope} · {entry['provider']} | {pkg} | `{entry['operator']}{entry['declared']}` | "
                          f"{entry['latest_stable'] or 'unknown'} | {entry['candidate'] or entry['status']} | "
                          f"{resolved(baseline,pkg,scope)} | {resolved(candidate,pkg,scope)} |")
    controlled = next(iter(partial["manifests"]))
    exp, expp = select(observed, controlled, partial["manifests"][controlled]["candidate_sha256"])
    if exp and exp["status"] == "passed":
        lines.extend(["", f"The separate Core-only [{controlled} qualification]({link(expp)}) retained Python "
            f"{resolved(exp,'python','runtime')} and ran Core {resolved(exp,'actions-core','runtime')}. "
            "Its receipt applies only to that pair."])
    lines.extend(["", "## Interpreting older versions", "",
        "Python stays within the declared minor line. The default RCC uv-runtime provider uses embedded uv 0.9.26's Python download catalog. "
        "The conda-forge owner uses its own builds. The policy preserves major versions and the minor line of pre-1.0 tools. "
        "A newer major or pre-1.0 minor needs a separate reviewed compatibility change. Candidate selection also requires an eligible package "
        "on every declared platform. Existing ranges remain ranges. Each index URL, current pin, selection reason and platform set is in the dated inventory.", "",
        "The published HTTP helper is transitive here. The observed application worker imported version 1.0.3. "
        "Independent native runs on Linux ARM64, Windows x64 and macOS ARM64 remain CI gates."])
    if "provider_tools" in audit:
        lines.extend(["", "## RCC provider tools", "",
            f"RCC {audit['rcc_version']} selection for the guarded plans. "
            "Package inventory below covers the software visible to task code. Traditional manifests use the Runtime compiler.", "",
            "| Manifest | Layer role | Tool | Version selection | Lock SHA-256 |", "|---|---|---|---|---|"])
        for name, layers in audit["provider_tools"].items():
            for layer in layers:
                lines.append(f"| `{name}` | {layer['layer']} · {layer['role']} | {layer['provider']} | "
                             f"{layer['version']} · {layer['selection']} | {layer['lock_sha256'] or '—'} |")
    (REVIEW/"dependency-status.md").write_text("\n".join(lines+detail)+"\n")


if __name__ == "__main__":
    main()
