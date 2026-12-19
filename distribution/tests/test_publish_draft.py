import hashlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

from distribution.publish_draft import PublishError, publish_draft, validate_assets
from distribution.release_catalog import build_release

ROOT = Path(__file__).resolve().parents[2]
TAG = "templates-v0.2.0"
COMMIT = "a" * 40


class DraftPublisherTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.assets = Path(self.temp.name) / "assets"
        build_release(ROOT, self.assets, TAG, 1, COMMIT)

    def test_validates_trusted_digest_checksums_and_archive_inventory(self):
        assets = validate_assets(self.assets, TAG, COMMIT)
        self.assertEqual(set(assets), {"catalog.json", "catalog.sha256", "SHA256SUMS",
                                       "csv-import-preflight-0.2.0.zip", "settlement-check-0.2.0.zip"})

    def test_refuses_modified_catalog_digest_or_archive_before_network(self):
        digest_file = self.assets / "catalog.sha256"
        original = digest_file.read_bytes()
        digest_file.write_text("0" * 64 + "\n")
        with patch("distribution.publish_draft.urlopen") as request:
            with self.assertRaisesRegex(PublishError, "Trusted catalog digest"):
                publish_draft(self.assets, TAG, COMMIT, "token")
            request.assert_not_called()
        digest_file.write_bytes(original)

        archive = self.assets / "csv-import-preflight-0.2.0.zip"
        original_archive = archive.read_bytes()
        archive.write_bytes(original_archive + b"tamper")
        with self.assertRaisesRegex(PublishError, "Archive bytes disagree"):
            validate_assets(self.assets, TAG, COMMIT)

    def test_creates_draft_and_idempotently_resumes_only_matching_assets(self):
        payloads = {path.name: path.read_bytes() for path in self.assets.iterdir()}
        state = {"release": None, "assets": [], "created": 0, "uploaded": []}

        def fake_urlopen(request, timeout=60):
            url = request.full_url
            method = request.method
            if url.endswith("/releases/tags/" + TAG):
                if state["release"] is None:
                    raise HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))
                return self._response({**state["release"], "assets": list(state["assets"])})
            if url.endswith("/commits/" + TAG):
                if state["release"] is None:
                    raise HTTPError(url, 404, "Not Found", {}, io.BytesIO(b""))
                return self._response({"sha": COMMIT})
            if url.endswith("/releases") and method == "POST":
                state["created"] += 1
                posted = json.loads(request.data)
                self.assertTrue(posted["draft"])
                state["release"] = {
                    "id": 7,
                    "tag_name": posted["tag_name"],
                    "target_commitish": posted["target_commitish"],
                    "draft": True,
                    "upload_url": "https://uploads.github.com/repos/joshyorko/actions-templates/releases/7/assets{?name,label}",
                    "html_url": "https://github.com/joshyorko/actions-templates/releases/tag/" + TAG,
                }
                return self._response(state["release"])
            if url.startswith("https://uploads.github.com/") and method == "POST":
                name = parse_qs(urlsplit(url).query)["name"][0]
                state["uploaded"].append(name)
                asset = {"name": name, "digest": "sha256:" + hashlib.sha256(request.data).hexdigest()}
                state["assets"].append(asset)
                return self._response(asset)
            self.fail(f"Unexpected request: {method} {url}")

        with patch("distribution.publish_draft.urlopen", side_effect=fake_urlopen):
            result = publish_draft(self.assets, TAG, COMMIT, "token")
            first_uploads = list(state["uploaded"])
            retried = publish_draft(self.assets, TAG, COMMIT, "token")

        self.assertTrue(result["draft"])
        self.assertEqual(result["assets"], retried["assets"])
        self.assertEqual(state["created"], 1)
        self.assertEqual(first_uploads, sorted(payloads))
        self.assertEqual(state["uploaded"], first_uploads)
        self.assertEqual(set(state["release"]), {"id", "tag_name", "target_commitish", "draft", "upload_url", "html_url"})

    def test_refuses_conflicting_existing_release_asset_without_replacement(self):
        state = {
            "id": 9,
            "tag_name": TAG,
            "target_commitish": COMMIT,
            "draft": True,
            "upload_url": "https://uploads.github.com/repos/joshyorko/actions-templates/releases/9/assets{?name,label}",
            "assets": [{"name": "catalog.json", "digest": "sha256:" + "0" * 64}],
        }

        def fake_urlopen(request, timeout=60):
            if request.method == "GET" and request.full_url.endswith("/releases/tags/" + TAG):
                return self._response(state)
            if request.method == "GET" and request.full_url.endswith("/commits/" + TAG):
                return self._response({"sha": COMMIT})
            self.fail("Publisher attempted a network write for a conflicting asset")

        with patch("distribution.publish_draft.urlopen", side_effect=fake_urlopen):
            with self.assertRaisesRegex(PublishError, "Refusing to replace"):
                publish_draft(self.assets, TAG, COMMIT, "token")

    @staticmethod
    def _response(value):
        return io.BytesIO(json.dumps(value).encode())


if __name__ == "__main__":
    unittest.main()
