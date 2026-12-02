"""Execute both bundled GitHub actions with a synthetic HTTP transport inside RCC."""
import json
import sys
from pathlib import Path
from unittest.mock import patch

import requests
from actions import Secret

sys.path.insert(0, str(Path.cwd() / "src"))
from github.create_actions import create_repository_issue
from github.get_actions import get_repository_commits
from github.models import CreateIssueData, RepositoryInfo


def main():
    repo = RepositoryInfo(owner_id="sample-owner", name="synthetic")
    secret = Secret.model_validate("synthetic")
    seen = []

    def transport(session, request, **kwargs):
        seen.append(request.method)
        response = requests.Response()
        if request.method == "GET" and request.url.endswith("/sample-owner/synthetic/commits?per_page=1"):
            body = [{"commit": {"message": "Synthetic commit"}}]
            response.status_code = 200
        elif request.method == "POST" and request.url.endswith("/sample-owner/synthetic/issues"):
            assert json.loads(request.body) == {"title": "Example", "body": "Synthetic body"}
            response.status_code = 201
            body = {"html_url": "https://example.invalid/issues/1"}
        else:
            raise ValueError("unexpected provider request")
        response._content = json.dumps(body).encode()
        return response

    with patch.object(requests.Session, "send", transport):
        commits = get_repository_commits(secret, repo, limit=1)
        issue = create_repository_issue(secret, repo, CreateIssueData(title="Example", body="Synthetic body"))
    if commits.result != ["Synthetic commit"] or issue.result != "Issue created: https://example.invalid/issues/1":
        raise ValueError("synthetic GitHub operations returned unexpected data")
    if seen != ["GET", "POST"]:
        raise ValueError("expected both provider requests")


if __name__ == "__main__":
    main()
