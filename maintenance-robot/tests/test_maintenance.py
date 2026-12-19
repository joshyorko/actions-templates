import json
import hashlib
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from indexes import PLATFORMS, same_family, wheel_platforms
from maintain import POLICY, attach_receipts, discover, plan, publish_stage
from manifests import pins, patched


EXAMPLE = """# actions-core=1.1.0 stays in this comment
dependencies:
  conda-forge: [python=3.12.12]
  pypi: ['actions-core=1.1.0', requests>=2.31.0]
dev-dependencies:
  conda-forge: [pytest=8.4.2]
"""


def index(source, package, python, uv_version):
    versions = {
        "python": ["3.12.12", "3.12.15", "3.13.1"],
        "actions-core": ["1.1.0", "1.1.1", "2.0.0"],
        "requests": ["2.32.5", "2.34.0"],
        "pytest": ["8.4.2", "9.0.0"],
    }
    return "https://example.invalid/fixture", {v: PLATFORMS for v in versions[package]}


class MaintenanceTests(unittest.TestCase):
    def test_shorthand_preserves_robot_and_action_dependency_shapes(self):
        guard = "dependencies: rcc-provider-plan-v1\nrcc:\n  schema-version: 1\n"
        managers = "  package-managers: {conda: rattler, pypi: uv}\n  channels: [conda-forge]\n"
        robot = guard + managers + """  dependencies:
    - python=3.12.12
    - pip: ['actions-core==1.1.0'] # preserve comment
"""
        action = "spec-version: v2\n" + guard + managers + """  dependencies:
    conda-forge: [python=3.12.12]
    pypi: ['actions-core==1.1.0'] # preserve comment
  dev-dependencies: {pypi: [pytest==8.4.2]}
"""
        for text in (robot, action):
            package = next(p for p in pins(text) if p.package == "actions-core")
            self.assertEqual(package.source, "pypi")
            self.assertEqual(patched(text, [(package, "1.1.1")]), text.replace("==1.1.0", "==1.1.1"))
        self.assertEqual(pins(action)[-1].section, "dev-dependencies")
        with self.assertRaises(ValueError):
            pins("spec-version: v2\n" + robot)
        with self.assertRaises(ValueError):
            pins(action.removeprefix("spec-version: v2\n"))

    def test_provider_tools_are_separate_from_task_packages(self):
        with TemporaryDirectory() as folder:
            root = Path(folder)
            path = root / "rattler-uv/package.yaml"
            path.parent.mkdir()
            path.write_text("""spec-version: v2
dependencies: rcc-provider-plan-v1
rcc:
  schema-version: 1
  layers:
    - {provider: rattler, channels: [conda-forge], packages: [python=3.12.12, uv=0.13.8]}
    - {provider: uv, packages: [actions-core==1.1.0]}
""")
            report, _ = plan(root, None, "actions-core", index)
            self.assertEqual(report["blockers"], [])
            owner, installer = report["provider_tools"]["rattler-uv/package.yaml"]
            self.assertEqual((owner["role"], owner["version"]), ("owner", "0.1.0"))
            self.assertEqual((installer["version"], installer["lock_sha256"]), ("0.9.26", None))
            task_uv = next(r for r in report["inventory"] if r["package"] == "uv")
            self.assertEqual(task_uv["declared"], "0.13.8")

            path.write_text("""spec-version: v2
dependencies: rcc-provider-plan-v1
rcc:
  schema-version: 1
  layers:
    - provider: uv-runtime
      tool-lock: {version: 0.13.8, location: private-fixture-marker}
      packages: [python=3.12.12]
    - {provider: uv, packages: [actions-core==1.1.0]}
""")
            report, staged = plan(root, None, None, index)
            owner, installer = report["provider_tools"]["rattler-uv/package.yaml"]
            self.assertEqual(installer["selection"], "inherited from uv-runtime")
            self.assertEqual(installer["version"], "0.13.8")
            self.assertEqual(owner["lock_sha256"], installer["lock_sha256"])
            self.assertTrue(report["blockers"])
            self.assertEqual(staged, {})
            self.assertNotIn("private-fixture-marker", json.dumps(report))

    def test_scalar_edit_preserves_every_other_byte_and_comments(self):
        text = EXAMPLE.replace("\n", "\r\n")
        core = next(p for p in pins(text) if p.package == "actions-core")
        result = patched(text, [(core, "1.1.1")])
        self.assertEqual(result, text.replace("'actions-core=1.1.0'", "'actions-core=1.1.1'"))

    def test_real_provider_shapes(self):
        root = Path(__file__).resolve().parents[2]
        for name, source in [("uv-native", "uv-runtime"), ("rattler-uv", "conda-forge")]:
            items = pins((root/name/"package.yaml").read_text())
            self.assertIn(("python", source), [(p.package, p.source) for p in items])
            self.assertIn(("actions-core", "pypi"), [(p.package, p.source) for p in items])

    def test_every_live_action_manifest_uses_guarded_shorthand(self):
        root = Path(__file__).resolve().parents[2]
        for name in discover(root):
            if not name.endswith("package.yaml"):
                continue
            with self.subTest(manifest=name):
                text = (root / name).read_text()
                self.assertIn("dependencies: rcc-provider-plan-v1\n", text)
                self.assertIn("  package-managers: {conda: ", text)
                self.assertNotIn("  layers:", text)
                self.assertNotIn("\ndev-dependencies:", text)
                self.assertTrue(all(p.operator in ("=", "==") for p in pins(text)))

    def test_guard_ambiguous_and_unowned_sources(self):
        for text in [EXAMPLE + "dependencies: {}\n", EXAMPLE.replace("requests>=2.31.0", "actions-core=1.1.1"),
                     EXAMPLE.replace("conda-forge:", "custom:"), EXAMPLE.replace("python=3.12.12", "&p python=3.12.12")]:
            with self.subTest(text=text), self.assertRaises(ValueError):
                pins(text)

    def test_group_planning_does_not_mutate_files(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "basic/package.yaml"
            manifest.parent.mkdir()
            manifest.write_text(EXAMPLE)
            report, staged = plan(root, None, "actions-http-helper", index)
            self.assertEqual(report["blockers"], [])
            self.assertEqual([r["package"] for r in report["changes"]], ["actions-core"])
            self.assertEqual(report["changes"][0]["new"], "1.1.1")
            self.assertEqual(manifest.read_text(), EXAMPLE)
            self.assertEqual(report["manifests"]["basic/package.yaml"]["candidate_sha256"],
                             hashlib.sha256(staged["basic/package.yaml"]).hexdigest())
            report, _ = plan(root, None, None, index)
            row = next(r for r in report["inventory"] if r["package"] == "requests")
            self.assertEqual(row["status"], "constraint-preserved")

    def test_missing_native_build_blocks_plan(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            p = root / "basic/package.yaml"
            p.parent.mkdir()
            p.write_text(EXAMPLE)
            def missing(*args):
                return "fixture", {"1.1.1": {"linux-64"}}
            report, staged = plan(root, None, "actions-core", missing)
            self.assertTrue(report["blockers"])
            self.assertEqual(staged, {})

    def test_stage_can_retry_and_refuses_source_or_different_existing_tree(self):
        with TemporaryDirectory() as directory:
            root = Path(directory) / "source"
            root.mkdir()
            stage = root.parent / "stage"
            files = {"basic/package.yaml": b"candidate"}
            publish_stage(stage, root, files)
            publish_stage(stage, root, files)
            self.assertEqual((stage / "basic/package.yaml").read_bytes(), b"candidate")
            with self.assertRaises(ValueError):
                publish_stage(stage, root, {"basic/package.yaml": b"different"})
            with self.assertRaises(ValueError):
                publish_stage(root / "inside", root, files)

    def test_qualification_cannot_mix_manifest_hashes_across_platforms(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            manifest = root / "basic/package.yaml"
            manifest.parent.mkdir()
            manifest.write_text(EXAMPLE)
            report, _ = plan(root, None, "actions-core", index)
            digests = report["manifests"]["basic/package.yaml"]
            files = []
            for target in POLICY["platforms"]:
                receipt = root / (target + ".json")
                files.append(receipt)
                row = {"manifest": "basic/package.yaml", "status": "passed",
                       "sha256": digests["source_sha256" if target == "win-64" else "candidate_sha256"],
                       "checks": {p: {"assertions": ["checked"]} for p in ("cold", "warm")},
                       "validated_pins": {"runtime/actions-core": "1.1.1"}}
                receipt.write_text(json.dumps({"schema_version": 1, "platform": target, "results": [row]}))
            attach_receipts(report, files)
            core = next(r for r in report["inventory"] if r["package"] == "actions-core")
            self.assertIsNone(core["qualified_pin"])
            win = root / "win-64.json"
            data = json.loads(win.read_bytes())
            data["results"][0]["sha256"] = digests["candidate_sha256"]
            win.write_text(json.dumps(data))
            attach_receipts(report, files)
            self.assertEqual(core["qualified_pin"], "1.1.1")

    def test_wheel_preflight_checks_platform_python_and_yank(self):
        wheel = {"packagetype": "bdist_wheel", "filename": "demo-1.0-cp310-abi3-macosx_11_0_universal2.whl"}
        self.assertEqual(wheel_platforms(wheel, "3.12.12"), {"osx-arm64"})
        self.assertEqual(wheel_platforms(wheel | {"requires_python": ">=3.13"}, "3.12.12"), set())
        self.assertEqual(wheel_platforms(wheel | {"yanked": True}, "3.12.12"), set())
        self.assertFalse(same_family("0.10.0", "0.9.26", "uv"))

    def test_discovery_skips_private_and_build_data(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            for name in ["basic", "devdata", ".local", "output"]:
                (root/name).mkdir()
                (root/name/"package.yaml").touch()
            self.assertEqual(discover(root), ["basic/package.yaml"])
