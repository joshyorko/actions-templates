"""Create or safely resume a gated draft Actions Templates release.

This command never publishes a release and never replaces an existing asset.
GitHub Environment protection must be configured on the workflow that invokes
it; the tag and repository settings must also prohibit tag movement/deletion.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import os
from pathlib import Path
from pathlib import PurePosixPath, PureWindowsPath
import re
import stat
from typing import Any
from urllib.error import HTTPError
from urllib.parse import quote, urlencode, urlsplit
from urllib.request import Request, urlopen
from zipfile import BadZipFile, ZipFile

REPOSITORY = "joshyorko/actions-templates"
TAG_PATTERN = re.compile(r"templates-v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\Z")
COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}\Z")


class PublishError(ValueError):
    """Refuse an unsafe or inconsistent draft-release operation."""


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def validate_assets(asset_dir: Path, tag: str, source_commit: str) -> dict[str, bytes]:
    """Validate generated assets and return their exact upload bytes."""
    if not TAG_PATTERN.fullmatch(tag):
        raise PublishError("Release tag must be templates-vMAJOR.MINOR.PATCH")
    if not COMMIT_PATTERN.fullmatch(source_commit):
        raise PublishError("Source commit must be a full lowercase Git SHA-1")
    if asset_dir.is_symlink():
        raise PublishError("Release assets must come from a regular directory")
    asset_dir = asset_dir.resolve(strict=True)
    if not asset_dir.is_dir():
        raise PublishError("Release assets must come from a regular directory")
    files = list(asset_dir.iterdir())
    if any(path.is_symlink() or not path.is_file() for path in files):
        raise PublishError("Release assets may contain only regular files")
    assets = {path.name: path.read_bytes() for path in files}
    try:
        catalog_bytes = assets["catalog.json"]
        trusted_digest = assets["catalog.sha256"].decode("ascii")
        checksums = assets["SHA256SUMS"].decode("ascii")
        catalog = json.loads(catalog_bytes)
    except (KeyError, UnicodeDecodeError, json.JSONDecodeError) as error:
        raise PublishError("Required release metadata is missing or invalid") from error
    if len(catalog_bytes) > 256 * 1024:
        raise PublishError("Runtime catalog exceeds its size limit")
    if not isinstance(catalog, dict) or (
        catalog.get("schema_version") != 1
        or catalog.get("repository") != REPOSITORY
        or catalog.get("release_tag") != tag
        or catalog.get("source_commit") != source_commit
        or not isinstance(catalog.get("revision"), int)
        or isinstance(catalog.get("revision"), bool)
        or catalog["revision"] < 1
    ):
        raise PublishError("Catalog release tag/source commit disagrees with the requested release")
    if trusted_digest != sha256(catalog_bytes) + "\n":
        raise PublishError("Trusted catalog digest does not match catalog.json")
    entries = catalog.get("templates")
    if not isinstance(entries, dict) or set(entries) != {"settlement-check", "csv-import-preflight"}:
        raise PublishError("Catalog must contain exactly the two approved applications")
    archive_names = []
    for template_id, entry in entries.items():
        if not isinstance(entry, dict) or set(entry) != {
            "version", "runtime", "rcc", "core", "archive_url", "size", "sha256", "files",
        }:
            raise PublishError(f"Invalid catalog entry for {template_id}")
        filename = f"{template_id}-{entry.get('version')}.zip"
        expected_url = f"https://github.com/{REPOSITORY}/releases/download/{tag}/{filename}"
        if entry.get("archive_url") != expected_url:
            raise PublishError(f"Invalid immutable archive URL for {template_id}")
        if (entry.get("runtime"), entry.get("rcc"), entry.get("core")) != ("1.4.0", "18.20.0", "1.1.2"):
            raise PublishError(f"Unexpected compatibility tuple for {template_id}")
        files = entry.get("files")
        if (not isinstance(files, list) or not files or any(not isinstance(name, str) for name in files)
                or files != sorted(files) or len(files) != len(set(files))
                or len({name.casefold() for name in files}) != len(files)
                or any(not _safe_name(name) for name in files)):
            raise PublishError(f"Invalid member inventory for {template_id}")
        archive_bytes = assets.get(filename)
        if (archive_bytes is None or not isinstance(entry.get("size"), int)
                or isinstance(entry.get("size"), bool) or not 1 <= entry["size"] <= 32 * 1024 * 1024
                or len(archive_bytes) != entry["size"]
                or not isinstance(entry.get("sha256"), str)
                or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                or sha256(archive_bytes) != entry["sha256"]):
            raise PublishError(f"Archive bytes disagree with catalog entry for {template_id}")
        try:
            with ZipFile(io.BytesIO(archive_bytes)) as archive:
                members = archive.infolist()
                names = [item.filename for item in members]
                if names != files or len(names) != len(set(names)):
                    raise PublishError(f"Archive members disagree with catalog entry for {template_id}")
                if any(item.is_dir() or stat.S_IFMT(item.external_attr >> 16) not in (0, stat.S_IFREG)
                       for item in members):
                    raise PublishError(f"Archive contains a non-regular member for {template_id}")
        except BadZipFile as error:
            raise PublishError(f"Invalid ZIP archive for {template_id}") from error
        archive_names.append(filename)
    expected_names = {"catalog.json", "catalog.sha256", "SHA256SUMS", *archive_names}
    if set(assets) != expected_names:
        raise PublishError("Release asset inventory does not match the catalog")
    expected_checksums = "".join(
        f"{sha256(assets[name])}  {name}\n"
        for name in sorted(set(archive_names) | {"catalog.json"})
    )
    if checksums != expected_checksums:
        raise PublishError("SHA256SUMS does not match the catalog and archives")
    return assets


def _safe_name(name: str) -> bool:
    path = PurePosixPath(name)
    windows = PureWindowsPath(name)
    return bool(
        name and "\\" not in name and "\x00" not in name
        and not path.is_absolute() and not windows.is_absolute() and not windows.drive
        and all(part not in {"", ".", ".."} for part in path.parts)
        and path.as_posix() == name
    )


def _api(method: str, url: str, token: str, data: bytes | None = None,
         content_type: str = "application/vnd.github+json") -> dict[str, Any]:
    request = Request(url, data=data, method=method, headers={
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {token}",
        "Content-Type": content_type,
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "actions-templates-release-publisher",
    })
    with urlopen(request, timeout=60) as response:
        raw = response.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise PublishError("GitHub API response exceeded the configured limit")
    if not raw:
        return {}
    parsed = json.loads(raw)
    if not isinstance(parsed, dict):
        raise PublishError("GitHub API returned an unexpected response")
    return parsed


def _release_for_tag(api_base: str, repository: str, tag: str, token: str) -> dict[str, Any] | None:
    url = f"{api_base}/repos/{repository}/releases/tags/{quote(tag, safe='')}"
    try:
        return _api("GET", url, token)
    except HTTPError as error:
        if error.code == 404:
            error.close()
            return None
        raise


def _tag_commit(api_base: str, repository: str, tag: str, token: str) -> str | None:
    url = f"{api_base}/repos/{repository}/commits/{quote(tag, safe='')}"
    try:
        return _api("GET", url, token).get("sha")
    except HTTPError as error:
        if error.code == 404:
            error.close()
            return None
        raise


def publish_draft(
    asset_dir: Path,
    tag: str,
    source_commit: str,
    token: str,
    repository: str = REPOSITORY,
    api_base: str = "https://api.github.com",
) -> dict[str, Any]:
    """Create/resume a draft, upload missing bytes, and verify without publishing."""
    if not token:
        raise PublishError("GITHUB_TOKEN is required")
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,98}/[A-Za-z0-9][A-Za-z0-9_.-]{0,98}", repository):
        raise PublishError("Invalid GitHub repository")
    parsed_api_base = urlsplit(api_base)
    if parsed_api_base.scheme != "https" or parsed_api_base.hostname != "api.github.com" or parsed_api_base.path not in {"", "/"}:
        raise PublishError("GitHub API base must be https://api.github.com")
    assets = validate_assets(asset_dir, tag, source_commit)
    expected = {name: sha256(data) for name, data in assets.items()}
    api_base = api_base.rstrip("/")
    release = _release_for_tag(api_base, repository, tag, token)
    if release is None:
        existing_tag_commit = _tag_commit(api_base, repository, tag, token)
        if existing_tag_commit is not None:
            raise PublishError("Release tag already exists without a resumable draft; refusing to adopt it")
        release = _api("POST", f"{api_base}/repos/{repository}/releases", token, json.dumps({
            "tag_name": tag,
            "target_commitish": source_commit,
            "name": tag,
            "body": f"Actions Templates catalog candidate. Source commit: {source_commit}.\n",
            "draft": True,
            "prerelease": False,
        }).encode("utf-8"))

    if release.get("tag_name") != tag or release.get("draft") is not True:
        raise PublishError("Existing release is not the expected unpublished draft")
    if release.get("target_commitish") != source_commit:
        raise PublishError("Existing draft belongs to a different source commit")
    resolved_commit = _tag_commit(api_base, repository, tag, token)
    if resolved_commit != source_commit:
        raise PublishError("Release tag does not resolve to the requested source commit")
    release_id = release.get("id")
    upload_url = str(release.get("upload_url", "")).replace("{?name,label}", "")
    if not isinstance(release_id, int) or not upload_url.startswith("https://uploads.github.com/"):
        raise PublishError("GitHub draft response has an unexpected release/upload identity")

    current = {item["name"]: item.get("digest") for item in release.get("assets", [])}
    for name, actual_digest in current.items():
        expected_digest = expected.get(name)
        if expected_digest is None or actual_digest != "sha256:" + expected_digest:
            raise PublishError(f"Refusing to replace conflicting existing asset {name}")
    for name, data in sorted(assets.items()):
        expected_digest = "sha256:" + expected[name]
        if name in current:
            continue
        upload_url_for_asset = upload_url + "?" + urlencode({"name": name})
        request = Request(upload_url_for_asset, data=data, method="POST", headers={
            "Accept": "application/vnd.github+json",
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/octet-stream",
            "User-Agent": "actions-templates-release-publisher",
        })
        try:
            with urlopen(request, timeout=120) as response:
                raw = response.read(1024 * 1024)
            uploaded = json.loads(raw)
            if uploaded.get("name") != name or uploaded.get("digest") != expected_digest:
                raise PublishError(f"GitHub upload verification failed for {name}")
        except HTTPError as error:
            if error.code != 422:
                raise
            error.close()
            # Another retry may have completed this exact upload concurrently.
            latest = _release_for_tag(api_base, repository, tag, token)
            remote = {item["name"]: item.get("digest") for item in (latest or {}).get("assets", [])}
            if remote.get(name) != expected_digest:
                raise PublishError(f"Concurrent upload left a conflicting asset {name}") from error

    verified = _release_for_tag(api_base, repository, tag, token)
    if not verified or verified.get("draft") is not True or verified.get("target_commitish") != source_commit:
        raise PublishError("Draft release changed while assets were being verified")
    remote_assets = {item["name"]: item.get("digest") for item in verified.get("assets", [])}
    if remote_assets != {name: "sha256:" + digest for name, digest in expected.items()}:
        raise PublishError("Final GitHub draft asset inventory/digests do not match")
    return {
        "release_id": release_id,
        "tag": tag,
        "source_commit": source_commit,
        "draft": True,
        "html_url": verified.get("html_url"),
        "assets": expected,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--assets", type=Path, required=True)
    parser.add_argument("--tag", required=True)
    parser.add_argument("--source-commit", required=True)
    parser.add_argument("--repository", default=os.environ.get("GITHUB_REPOSITORY", REPOSITORY))
    args = parser.parse_args()
    try:
        result = publish_draft(args.assets, args.tag, args.source_commit,
                               os.environ.get("GITHUB_TOKEN", ""), args.repository)
    except (OSError, HTTPError, PublishError, json.JSONDecodeError) as error:
        parser.error(str(error))
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
