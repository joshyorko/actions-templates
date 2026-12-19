"""Regression tests for pinned external tool release lookup."""

import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

MAINTENANCE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(MAINTENANCE))
_runner_temp = tempfile.TemporaryDirectory(prefix="template-maintenance-tests-")
os.environ.setdefault("RUNNER_TEMP", _runner_temp.name)
import ci  # noqa: E402


class VerifyReleasePolicyTests(unittest.TestCase):
    @staticmethod
    def _release(repo, tag, mismatch=False):
        command = "rcc" if repo == "rcc" else "action-server"
        assets = {}
        for platform_pins in ci.PINS.values():
            name, sha = platform_pins[command]
            assets[name] = "sha256:" + ("0" * 64 if mismatch else sha)
        return {"tag_name": tag, "assets": [{"name": name, "digest": sha} for name, sha in assets.items()]}

    def test_newer_releases_do_not_break_exact_pinned_release_resolution(self):
        urls = []

        def response(url, timeout):
            urls.append(url)
            if "repos/joshyorko/rcc/" in url:
                payload = self._release("rcc", "v18.20.0")
            elif "repos/joshyorko/actions/" in url:
                payload = self._release("actions", "actions-runtime-1.2.0")
            else:
                self.fail(f"Unexpected release lookup: {url}")
            self.assertEqual(timeout, 30)
            return io.BytesIO(json.dumps(payload).encode())

        with patch.object(ci.urllib.request, "urlopen", side_effect=response):
            ci.verify_release_policy()

        self.assertEqual(
            urls,
            [
                "https://api.github.com/repos/joshyorko/rcc/releases/tags/v18.20.0",
                "https://api.github.com/repos/joshyorko/actions/releases/tags/actions-runtime-1.2.0",
            ],
        )
        self.assertFalse(any(url.endswith("/latest") for url in urls))

    def test_pinned_asset_digest_mismatch_fails_closed(self):
        def response(url, timeout):
            repo = "rcc" if "repos/joshyorko/rcc/" in url else "actions"
            tag = "v18.20.0" if repo == "rcc" else "actions-runtime-1.2.0"
            return io.BytesIO(json.dumps(self._release(repo, tag, mismatch=True)).encode())

        with patch.object(ci.urllib.request, "urlopen", side_effect=response):
            with self.assertRaisesRegex(SystemExit, "Release asset mismatch"):
                ci.verify_release_policy()


if __name__ == "__main__":
    unittest.main()
