"""Read bounded, public indexes. Selection produces candidates for native qualification."""
import json
from collections import defaultdict
from functools import lru_cache
from time import sleep
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from packaging.specifiers import SpecifierSet
from packaging.utils import parse_wheel_filename
from packaging.version import InvalidVersion, Version


PLATFORMS = frozenset(("linux-64", "linux-aarch64", "win-64", "osx-arm64"))
MAX_INDEX = 32 * 1024 * 1024


@lru_cache(maxsize=32)
def fetch(url):
    for attempt in range(2):
        try:
            request = Request(url, headers={"User-Agent": "actions-templates-maintenance/1"})
            with urlopen(request, timeout=15) as response:
                data = response.read(MAX_INDEX + 1)
            if len(data) > MAX_INDEX:
                raise ValueError("package index exceeds size limit")
            return json.loads(data)
        except HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt:
                raise ValueError(f"package index HTTP {exc.code}") from None
        except (URLError, TimeoutError, OSError):
            if attempt:
                raise ValueError("package index unavailable after two attempts") from None
        sleep(0.3)


def stable(raw):
    try:
        version = Version(raw)
    except InvalidVersion:
        return False
    return not (version.is_prerelease or version.is_devrelease or version.local)


def wheel_platforms(file, python):
    if file.get("yanked") or file.get("packagetype") != "bdist_wheel":
        return set()
    if not SpecifierSet(file.get("requires_python") or "").contains(python):
        return set()
    _, _, _, tags = parse_wheel_filename(file["filename"])
    major, minor = Version(python).release[:2]
    current = f"cp{major}{minor}"
    compatible = set()
    for t in tags:
        abi3 = (t.abi == "abi3" and t.interpreter.startswith(f"cp{major}")
                and t.interpreter[3:].isdigit() and int(t.interpreter[3:]) <= minor)
        if t.interpreter not in (current, f"py{major}", f"py{major}{minor}") and not abi3:
            continue
        if t.abi not in ("abi3", "none", current):
            continue
        if t.platform == "any":
            return PLATFORMS
        if t.platform.startswith("manylinux") and t.platform.endswith("x86_64"):
            compatible.add("linux-64")
        if t.platform.startswith("manylinux") and t.platform.endswith("aarch64"):
            compatible.add("linux-aarch64")
        if t.platform == "win_amd64":
            compatible.add("win-64")
        if t.platform.startswith("macosx_"):
            arch = t.platform.split("_", 3)[-1]
            if arch in ("arm64", "universal2"):
                compatible.add("osx-arm64")
    return compatible


@lru_cache(maxsize=128)
def offerings(source, package, python, uv_version):
    available = defaultdict(set)
    if source == "pypi":
        url = f"https://pypi.org/pypi/{package}/json"
        for version, files in fetch(url)["releases"].items():
            if not stable(version) or not any(not f.get("yanked") for f in files):
                continue
            available[version]  # A published sdist alone has no wheel qualification.
            for file in files:
                available[version].update(wheel_platforms(file, python))
    elif source == "conda-forge":
        url = f"https://api.anaconda.org/package/conda-forge/{package}"
        for f in fetch(url)["files"]:
            if "main" not in f["labels"] or not stable(f["version"]):
                continue
            platform = f["attrs"].get("subdir")
            if platform == "noarch":
                available[f["version"]].update(PLATFORMS)
            elif platform:
                available[f["version"]].add(platform)
    else:
        if package != "python":
            raise ValueError("uv-runtime only provides Python")
        url = f"https://raw.githubusercontent.com/astral-sh/uv/{uv_version}/crates/uv-python/download-metadata.json"
        for entry in fetch(url).values():
            if entry["name"] != "cpython" or entry["variant"] or entry["prerelease"] or not entry["sha256"]:
                continue
            arch = entry["arch"]
            target = (entry["os"], arch["family"], entry["libc"])
            platform = {("linux", "x86_64", "gnu"): "linux-64", ("windows", "x86_64", "none"): "win-64",
                        ("linux", "aarch64", "gnu"): "linux-aarch64", ("darwin", "aarch64", "none"): "osx-arm64"}.get(target)
            if platform and not arch["variant"]:
                version = f"{entry['major']}.{entry['minor']}.{entry['patch']}"
                available[version].add(platform)
    if not available:
        raise ValueError("no stable releases found in provider index")
    return url, available


def same_family(raw, current, name):
    candidate, installed = Version(raw), Version(current)
    depth = 2 if name == "python" or installed.major == 0 else 1
    return candidate.release[:depth] == installed.release[:depth]
