import hashlib
import json
from pathlib import Path
import shutil
import stat
import tempfile
import unittest
import zipfile

from distribution.release_catalog import (
    ARCHIVE_FIELDS,
    CORE,
    RCC,
    RUNTIME,
    RELEASE_TAG,
    ReleaseCatalogError,
    build_release,
)

ROOT = Path(__file__).resolve().parents[2]


class ReleaseCatalogTests(unittest.TestCase):
    def test_release_schema_matches_runtime_1_4_consumer_contract(self):
        with tempfile.TemporaryDirectory() as folder:
            receipt = build_release(ROOT, Path(folder) / "one", "templates-v1.0.0", 1, "a" * 40)
            catalog = receipt["catalog"]

            self.assertEqual(
                set(catalog),
                {"schema_version", "repository", "release_tag", "revision", "source_commit", "templates"},
            )
            self.assertEqual(catalog["schema_version"], 1)
            self.assertEqual(catalog["repository"], "joshyorko/actions-templates")
            self.assertEqual(catalog["release_tag"], "templates-v1.0.0")
            self.assertEqual(catalog["revision"], 1)
            self.assertEqual(catalog["source_commit"], "a" * 40)
            self.assertEqual(set(catalog["templates"]), {"settlement-check", "csv-import-preflight"})

            for template_id, entry in catalog["templates"].items():
                self.assertEqual(set(entry), ARCHIVE_FIELDS)
                self.assertEqual((entry["runtime"], entry["rcc"], entry["core"]), (RUNTIME, RCC, CORE))
                self.assertEqual(entry["version"], "0.2.0")
                self.assertEqual(
                    entry["archive_url"],
                    f"https://github.com/joshyorko/actions-templates/releases/download/templates-v1.0.0/{template_id}-0.2.0.zip",
                )
                self.assertEqual(len(entry["sha256"]), 64)
                self.assertGreater(entry["size"], 0)

    def test_builds_are_byte_deterministic_and_archives_have_fixed_metadata(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            first = build_release(ROOT, root / "first", "templates-v1.0.0", 1, "b" * 40)
            second = build_release(ROOT, root / "second", "templates-v1.0.0", 1, "b" * 40)

            self.assertEqual(first["assets"], second["assets"])
            for filename in first["assets"]:
                self.assertEqual((root / "first" / filename).read_bytes(), (root / "second" / filename).read_bytes())
            self.assertEqual(
                hashlib.sha256((root / "first/catalog.json").read_bytes()).hexdigest(),
                (root / "first/catalog.sha256").read_text().strip(),
            )

            for archive_path in (root / "first").glob("*.zip"):
                with zipfile.ZipFile(archive_path) as archive:
                    names = archive.namelist()
                    self.assertEqual(names, sorted(names))
                    for member in archive.infolist():
                        self.assertEqual(member.date_time, (1980, 1, 1, 0, 0, 0))
                        self.assertEqual(member.compress_type, zipfile.ZIP_STORED)
                        self.assertEqual(member.external_attr >> 16, stat.S_IFREG | 0o644)

    def test_existing_output_is_never_overwritten(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "release"
            output.mkdir()
            protected = output / "catalog.json"
            protected.write_text("preserve\n")
            with self.assertRaisesRegex(ReleaseCatalogError, "new or empty"):
                build_release(ROOT, output, "templates-v1.0.0", 1, "c" * 40)
            self.assertEqual(protected.read_text(), "preserve\n")

    def test_invalid_release_identity_and_revision_are_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            output = Path(folder) / "release"
            for tag, revision, commit in (
                ("latest", 1, "d" * 40),
                ("templates-v1.0.0", 0, "d" * 40),
                ("templates-v1.0.0", 1, "D" * 40),
            ):
                with self.subTest(tag=tag, revision=revision, commit=commit):
                    with self.assertRaises(ReleaseCatalogError):
                        build_release(ROOT, output, tag, revision, commit)

    def test_source_inventory_escape_is_rejected_before_writing_archive(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder) / "repo"
            shutil.copytree(ROOT / "distribution", root / "distribution", ignore=shutil.ignore_patterns("archives", "tests", "__pycache__"))
            shutil.copytree(ROOT / "applications", root / "applications")
            shutil.copytree(ROOT / "review/prototype/settlement-check", root / "review/prototype/settlement-check")
            inventory_path = root / "distribution/catalog.json"
            inventory = json.loads(inventory_path.read_text())
            inventory["csv-import-preflight"]["files"][0] = "../outside.txt"
            inventory_path.write_text(json.dumps(inventory))
            output = Path(folder) / "out"

            with self.assertRaisesRegex(ReleaseCatalogError, "Invalid file inventory"):
                build_release(root, output, "templates-v1.0.0", 1, "e" * 40)
            self.assertFalse(output.exists())


if __name__ == "__main__":
    unittest.main()
