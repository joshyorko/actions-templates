"""Read-only smoke of the released Runtime packager on staged, tracked files."""
import hashlib
import io
import json
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from ci import ROOT, TEMP, require, sha, stage

PACKAGER_SHA256 = "c542c3a26221dabd86e0b6aff0aa8a784dfb0c240350bf289987be4ce0f40eed"


def check(packager):
    require(sha(packager) == PACKAGER_SHA256, "Unexpected Runtime packager")
    names = [name for name in stage() if name.endswith("/package.yaml")]
    receipt = {"status": "passed", "packager_sha256": PACKAGER_SHA256, "templates": {}}
    if names:
        with tempfile.TemporaryDirectory(dir=TEMP) as scratch:
            work = Path(scratch)
            source = work / "templates"
            contents = {}
            entries = []
            for name in names:
                folder = Path(name).parent
                ident = folder.name
                require(ident not in contents, "Duplicate template directory name")
                records = contents[ident] = {}
                tracked = subprocess.check_output(["git", "ls-files", "-z", "--", folder.as_posix()], cwd=ROOT)
                for item in tracked.decode().split("\0"):
                    if not item:
                        continue
                    path = ROOT / item
                    relative = path.relative_to(ROOT / folder)
                    require(path.resolve() == path and path.is_file(), "Unexpected template file type")
                    require(not any(part.startswith(".env") or part in {"__pycache__", "output", ".venv"}
                                    for part in relative.parts), "Unexpected tracked environment or scratch file")
                    dest = source / ident / relative
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(path, dest)
                    records[relative.as_posix()] = sha(path)
                entries.append({"id": ident, "name": ident, "desc": "qualification"})
            config = work / "templates.json"
            config.write_text(json.dumps({"templates": entries}), encoding="utf-8")
            for run in ("first", "second"):
                subprocess.run([sys.executable, str(packager), "--template-root", str(source),
                                "--config", str(config), "--output-dir", str(work / run)], check=True)
            archive = work / "first/action-templates.zip"
            receipt["bundle_sha256"] = sha(archive)
            require(sha(work / "second/action-templates.zip") == receipt["bundle_sha256"],
                    "Repeated build produced different bytes")
            metadata = json.loads((work / "first/action-templates.yaml").read_text())
            require(metadata["hash"] == receipt["bundle_sha256"] and set(metadata["templates"]) == set(contents),
                    "Embedded manifest does not describe the produced archive")
            with zipfile.ZipFile(archive) as bundle:
                require(sorted(bundle.namelist()) == sorted(key + ".zip" for key in contents), "Unexpected archive set")
                for key, expected in contents.items():
                    inner = bundle.read(key + ".zip")
                    require(inner == (work / "first/zips" / (key + ".zip")).read_bytes(), "Inner ZIP disagrees")
                    with zipfile.ZipFile(io.BytesIO(inner)) as template:
                        require(sorted(template.namelist()) == sorted(expected), "Archive paths differ from source")
                        require(all(hashlib.sha256(template.read(path)).hexdigest() == digest
                                    for path, digest in expected.items()), "Archive file bytes differ from source")
                    receipt["templates"][key] = {"sha256": hashlib.sha256(inner).hexdigest(), "files": len(expected)}
    (TEMP / "archive-receipt.json").write_text(json.dumps(receipt, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    check(Path(sys.argv[1]).resolve(strict=True))
