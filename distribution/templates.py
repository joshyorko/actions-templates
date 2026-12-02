"""Build a reviewed template or install a digest-pinned local archive into a new directory."""
import argparse
import hashlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
CATALOG = json.loads((ROOT / "distribution/catalog.json").read_text())
PACKAGER = "c542c3a26221dabd86e0b6aff0aa8a784dfb0c240350bf289987be4ce0f40eed"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verify(data, entry):
    with ZipFile(io.BytesIO(data)) as z:
        if sorted(z.namelist()) != sorted(entry["files"]) or sum(m.file_size for m in z.infolist()) > 4_000_000:
            raise ValueError("Unexpected archive contents")
        return {name: z.read(name) for name in entry["files"]}


def build(name, packager, dest):
    entry = CATALOG[name]
    if digest(packager.read_bytes()) != PACKAGER:
        raise ValueError("Unexpected packager digest")
    with TemporaryDirectory() as tmp:
        work = Path(tmp)
        src = ROOT / entry["source"]
        contents = {}
        for rel in entry["files"]:
            file = src / rel
            if file.resolve() != file or not file.is_file():
                raise ValueError("Expected regular project file")
            contents[rel] = file.read_bytes()
            member = work / "inputs" / name / rel
            member.parent.mkdir(parents=True, exist_ok=True)
            member.write_bytes(contents[rel])
        config = work / "config.json"
        config.write_text(json.dumps({"templates": [{"id": name, "name": name, "desc": name}]}))
        built = []
        for target in ("first", "second"):
            subprocess.run([sys.executable, str(packager), "--template-root", str(work / "inputs"),
                            "--config", str(config), "--output-dir", str(work / target)], check=True)
            built.append((work / target / "zips" / (name + ".zip")).read_bytes())
        if built[0] != built[1] or verify(built[0], entry) != contents:
            raise ValueError("Package failed reproducibility or byte verification")
        dest.mkdir(parents=True, exist_ok=True)
        filename = f"{name}-{entry['version']}.zip"
        path = dest / filename
        if path.exists() and path.read_bytes() != built[0]:
            raise ValueError("Existing archive differs")
        if not path.exists():
            with TemporaryDirectory(dir=dest) as staging:
                complete = Path(staging) / filename
                complete.write_bytes(built[0])
                try:
                    os.link(complete, path)
                except FileExistsError:
                    if path.read_bytes() != built[0]:
                        raise ValueError("Concurrent build has different bytes")
        receipt = {k: entry[k] for k in ("version", "runtime", "rcc", "core")}
        receipt.update(name=name, file=filename, sha256=digest(built[0]), members=len(contents))
        print(json.dumps(receipt))


def install(name, archive, expected, dest):
    if archive.stat().st_size > 4_000_000 or dest.exists() or dest.is_symlink():
        raise ValueError("Expected a small archive and a new destination")
    data = archive.read_bytes()
    if digest(data) != expected:
        raise ValueError("Archive digest mismatch")
    files = verify(data, CATALOG[name])
    dest.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=dest.parent) as tmp:
        stage = Path(tmp) / "project"
        for rel, data in files.items():
            path = stage / rel
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(data)
        stage.rename(dest)  # a concurrent completed project is nonempty


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    sub = cli.add_subparsers(dest="command", required=True)
    for cmd, fields in (("build", ("packager", "dest")), ("install", ("archive", "sha256", "dest"))):
        parser = sub.add_parser(cmd)
        parser.add_argument("name", choices=sorted(CATALOG))
        for field in fields:
            parser.add_argument(field, type=str if field == "sha256" else Path)
    args = vars(cli.parse_args())
    fn = {"build": build, "install": install}[args.pop("command")]
    fn(**args)
