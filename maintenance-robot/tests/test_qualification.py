"""Fail-closed qualification and observable application checks."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from qualification_cases import exercise
from qualify import main, verified_pins


class QualificationTest(unittest.TestCase):
    def test_rejects_unknown_manifest_before_launch(self):
        with tempfile.TemporaryDirectory() as work:
            report = Path(work) / "receipt.json"
            status = main(["--root", work, "--manifest", "another/package.yaml",
                           "--report", str(report)])
            self.assertEqual(1, status)
            self.assertEqual("blocked", json.loads(report.read_text())["status"])

    def test_requires_actual_result_for_echo(self):
        rpc = Mock(side_effect=[{"tools": [{"name": "echo"}]},
                                {"content": [{"type": "text", "text": "OK"}]}])
        with self.assertRaisesRegex(ValueError, "mismatch"):
            exercise("uv-native", rpc, Path.cwd())

    def test_wrong_dev_dependency_blocks_exact_pins(self):
        with tempfile.TemporaryDirectory() as work:
            manifest = Path(work) / "package.yaml"
            manifest.write_text("dependencies:\n  pypi: [requests>=2.31.0]\n"
                                "dev-dependencies:\n  conda-forge: [pytest=8.4.2]\n")
            runtime = {"python_distributions": {"requests": "2.33.0"}}
            with self.assertRaisesRegex(ValueError, "dev pytest differs"):
                verified_pins(manifest, {"runtime": runtime, "dev": {"conda": {"pytest": "7.0.0"}}})
            pins = verified_pins(manifest, {"runtime": runtime, "dev": {"conda": {"pytest": "8.4.2"}}})
            self.assertEqual({"runtime/requests": "2.33.0", "dev/pytest": "8.4.2"}, pins)

class CompatibilityGateTest(unittest.TestCase):
    def test_rejects_old_sdk_and_zero_tests(self):
        from sdk_gate import check
        from qualify import command
        import os
        import sys
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "package.yaml"
            path.write_text("dependencies: {pypi: [actions-core=1.1.0]}\n")
            with self.assertRaisesRegex(ValueError, "exact compatible pin"):
                check(path)
            with self.assertRaisesRegex(ValueError, "no positive test count"):
                command([sys.executable, "-c", "print('Ran 0 tests')"], Path(tmp), os.environ.copy(),
                        "empty suite", require_tests=True)
