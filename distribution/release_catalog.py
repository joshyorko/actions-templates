"""Build deterministic, Runtime 1.4.0-compatible release catalog assets."""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import stat
from typing import Any
import zipfile

REPOSITORY = "joshyorko/actions-templates"
RUNTIME = "1.4.0"
RCC = "18.20.0"
CORE = "1.1.2"
MAX_ARCHIVE_BYTES = 32 * 1024 * 1024
HEX40 = re.compile(r"[0-9a-f]{40}\Z")
VERSION = re.compile(r"(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
RELEASE_TAG = re.compile(r"templates-v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
INVENTORY_FIELDS = {"source", "version", "runtime", "rcc", "core", "files"}
ARCHIVE_FIELDS = {"version", "runtime", "rcc", "core", "archive_url", "size", "sha256", "files"}


class ReleaseCatalogError(ValueError):
    """The source inventory cannot produce a valid immutable catalog."""


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def safe_member_name(name: str) -> bool:
    path = PurePosixPath(name)
    windows_path = PureWindowsPath(name)
    return bool(
        name
        and "\\" not in name
        and "\x00" not in name
        and not path.is_absolute()
        and not windows_path.is_absolute()
        and not windows_path.drive
        and all(part not in {"", ".", ".."} for part in path.parts)
        and path.as_posix() == name
    )


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ReleaseCatalogError(message)


def _read_inventory(root: Path) -> dict[str, dict[str, Any]]:
    try:
        inventory = json.loads((root / "distribution/catalog.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise ReleaseCatalogError("Build inventory is missing or invalid JSON") from error
    _require(isinstance(inventory, dict) and set(inventory) == {"settlement-check", "csv-import-preflight"},
             "Build inventory must contain exactly the two independently released applications")

    for template_id, entry in inventory.items():
        _require(isinstance(entry, dict) and set(entry) == INVENTORY_FIELDS,
                 f"Unsupported build inventory shape for {template_id}")
        _require(VERSION.fullmatch(str(entry["version"])) is not None,
                 f"Invalid template version for {template_id}")
        _require((entry["runtime"], entry["rcc"], entry["core"]) == (RUNTIME, RCC, CORE),
                 f"{template_id} is not qualified for Runtime/RCC/Core {RUNTIME}/{RCC}/{CORE}")
        _require(isinstance(entry["source"], str) and safe_member_name(entry["source"]),
                 f"Unsafe source directory for {template_id}")
        files = entry["files"]
        _require(isinstance(files, list) and files and all(isinstance(name, str) and safe_member_name(name) for name in files),
                 f"Invalid file inventory for {template_id}")
        _require(files == sorted(files) and len(files) == len(set(files))
                 and len({name.casefold() for name in files}) == len(files),
                 f"File inventory for {template_id} must be sorted and collision-free")
        _require("package.yaml" in files and "README.md" in files,
                 f"{template_id} needs its manifest and README in the release inventory")

        source = root / entry["source"]
        _require(source.resolve() == source and source.is_dir(), f"Source directory is unsafe for {template_id}")
        actual_files = []
        for path in source.rglob("*"):
            _require(not path.is_symlink(), f"Source tree contains a symbolic link: {path.relative_to(root)}")
            if path.is_file():
                actual_files.append(path.relative_to(source).as_posix())
        _require(sorted(actual_files) == files, f"Source files differ from the explicit inventory for {template_id}")
        manifest = source / "package.yaml"
        _require(manifest.resolve() == manifest and manifest.is_file(), f"Manifest is unsafe for {template_id}")
        manifest_text = manifest.read_text(encoding="utf-8")
        _require(re.search(rf"(?m)^version:\s*['\"]?{re.escape(entry['version'])}['\"]?\s*$", manifest_text) is not None,
                 f"Manifest version disagrees with the build inventory for {template_id}")
        _require(re.search(r"actions-core\s*==\s*1\.1\.2\b", manifest_text) is not None,
                 f"{template_id} must directly pin released Actions Core 1.1.2")
        _require("actions-work-items" not in manifest_text and "actions-robot-utils" not in manifest_text,
                 f"{template_id} declares an unrelated SDK dependency")
    return inventory


def _archive(root: Path, entry: dict[str, Any]) -> bytes:
    source = root / entry["source"]
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_STORED, strict_timestamps=True) as archive:
        for name in entry["files"]:
            path = source / PurePosixPath(name)
            _require(path.resolve() == path and path.is_file() and not path.is_symlink(),
                     f"Expected a regular source file: {entry['source']}/{name}")
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.create_system = 3
            info.compress_type = zipfile.ZIP_STORED
            info.external_attr = (stat.S_IFREG | 0o644) << 16
            info.internal_attr = 0
            info.extra = b""
            info.comment = b""
            archive.writestr(info, path.read_bytes())
    data = output.getvalue()
    _require(0 < len(data) <= MAX_ARCHIVE_BYTES, f"Archive size exceeds Runtime 1.4.0 limit for {entry['source']}")
    return data


def build_release(
    root: Path,
    output: Path,
    release_tag: str,
    revision: int,
    source_commit: str,
) -> dict[str, Any]:
    """Create all archive, catalog, and digest files without overwriting output."""
    root = root.resolve(strict=True)
    _require(RELEASE_TAG.fullmatch(release_tag) is not None,
             "Release tag must be an immutable templates-vMAJOR.MINOR.PATCH tag")
    _require(isinstance(revision, int) and not isinstance(revision, bool) and revision >= 1,
             "Catalog revision must be a positive integer")
    _require(isinstance(source_commit, str) and HEX40.fullmatch(source_commit) is not None,
             "Source commit must be a full lowercase Git SHA-1")
    _require(source_commit == source_commit.lower(), "Source commit must use lowercase hex")
    inventory = _read_inventory(root)

    output = output.absolute()
    _require(not output.is_symlink(), "Release output must not be a symlink")
    if output.exists():
        _require(output.is_dir() and not any(output.iterdir()), "Release output must be a new or empty directory")
    else:
        output.mkdir(parents=True)

    templates: dict[str, dict[str, Any]] = {}
    assets: dict[str, bytes] = {}
    for template_id in sorted(inventory):
        entry = inventory[template_id]
        archive_data = _archive(root, entry)
        filename = f"{template_id}-{entry['version']}.zip"
        archive_url = f"https://github.com/{REPOSITORY}/releases/download/{release_tag}/{filename}"
        templates[template_id] = {
            "version": entry["version"],
            "runtime": entry["runtime"],
            "rcc": entry["rcc"],
            "core": entry["core"],
            "archive_url": archive_url,
            "size": len(archive_data),
            "sha256": digest(archive_data),
            "files": entry["files"],
        }
        assets[filename] = archive_data

    catalog = {
        "schema_version": 1,
        "repository": REPOSITORY,
        "release_tag": release_tag,
        "revision": revision,
        "source_commit": source_commit,
        "templates": templates,
    }
    catalog_bytes = (json.dumps(catalog, ensure_ascii=False, indent=2, sort_keys=True) + "\n").encode("utf-8")
    _require(len(catalog_bytes) <= 256 * 1024, "Catalog exceeds Runtime 1.4.0 size limit")
    assets["catalog.json"] = catalog_bytes
    catalog_digest = digest(catalog_bytes)
    assets["catalog.sha256"] = (catalog_digest + "\n").encode("ascii")
    checksums = "".join(f"{digest(data)}  {name}\n" for name, data in sorted(assets.items()) if name != "catalog.sha256")
    assets["SHA256SUMS"] = checksums.encode("ascii")

    for name, data in assets.items():
        path = output / name
        _require(not path.exists() and not path.is_symlink(), f"Refusing to overwrite release asset {name}")
        path.write_bytes(data)

    return {
        "release_tag": release_tag,
        "revision": revision,
        "source_commit": source_commit,
        "catalog_sha256": catalog_digest,
        "assets": {name: {"size": len(data), "sha256": digest(data)} for name, data in sorted(assets.items())},
        "catalog": catalog,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--release-tag", required=True)
    parser.add_argument("--revision", required=True, type=int)
    parser.add_argument("--source-commit", default=os.environ.get("GITHUB_SHA"))
    args = parser.parse_args()
    if args.source_commit is None:
        parser.error("--source-commit or GITHUB_SHA is required")
    try:
        receipt = build_release(args.root, args.output, args.release_tag, args.revision, args.source_commit)
    except (OSError, ReleaseCatalogError) as error:
        parser.error(str(error))
    print(json.dumps(receipt, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
