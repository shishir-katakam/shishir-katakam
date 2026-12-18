#!/usr/bin/env python3
"""Refresh the Open Source Contributions section of the profile README.

Uses only the Python standard library. Queries the public GitHub Search API
for pull requests authored by SHISHIR_USERNAME outside their own repos, marks
each one Merged or Open, skips closed-unmerged PRs, and rewrites the block
between the OSS-CONTRIBUTIONS markers in README.md.

Environment:
    GITHUB_TOKEN (or GH_TOKEN): optional token used to raise API rate limits.
                                 Without one, the unauthenticated public API is used.
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

USERNAME = "shishir-katakam"
API_URL = "https://api.github.com/search/issues"
START_MARKER = "<!-- OSS-CONTRIBUTIONS:START -->"
END_MARKER = "<!-- OSS-CONTRIBUTIONS:END -->"
PER_PAGE = 20
README_PATH = Path(__file__).resolve().parents[2] / "README.md"


def get_token() -> str | None:
    for name in ("GITHUB_TOKEN", "GH_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def github_get(url: str, token: str | None) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": f"{USERNAME}-profile-readme-updater",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers)
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.load(response)
    except urllib.error.HTTPError:
        raise
    except urllib.error.URLError as error:
        raise SystemExit(f"Could not reach the GitHub API: {error.reason}") from error


def fetch_pull_requests(token: str | None) -> list[dict]:
    query = urllib.parse.urlencode(
        {
            "q": f"author:{USERNAME} type:pr -user:{USERNAME}",
            "sort": "updated",
            "order": "desc",
            "per_page": PER_PAGE,
        }
    )
    url = f"{API_URL}?{query}"

    if token:
        try:
            return github_get(url, token).get("items", [])
        except urllib.error.HTTPError as error:
            if error.code not in (401, 403):
                body = error.read().decode("utf-8", errors="replace")
                raise SystemExit(
                    f"GitHub API request failed with HTTP {error.code}: {body[:300]}"
                ) from error
            print(
                f"Token was rejected with HTTP {error.code}; retrying unauthenticated.",
                file=sys.stderr,
            )

    try:
        return github_get(url, None).get("items", [])
    except urllib.error.HTTPError as error:
        body = error.read().decode("utf-8", errors="replace")
        raise SystemExit(
            f"GitHub API request failed with HTTP {error.code}: {body[:300]}"
        ) from error


def pr_status(item: dict) -> str | None:
    pull_request = item.get("pull_request") or {}
    if pull_request.get("merged_at"):
        return "Merged"
    if item.get("state") == "open":
        return "Open"
    return None


def clean_title(title: str) -> str:
    title = " ".join(title.split())
    title = title.replace("|", "\\|")
    if len(title) > 90:
        title = title[:87].rstrip() + "..."
    return title


def format_section(items: list[dict]) -> str:
    rows = []
    for item in items:
        status = pr_status(item)
        if status is None:
            continue
        repo_url = item.get("repository_url", "")
        repo = repo_url.split("/repos/", 1)[-1] if "/repos/" in repo_url else ""
        number = item.get("number")
        url = item.get("html_url") or f"https://github.com/{repo}/pull/{number}"
        title = clean_title(item.get("title") or "")
        updated = (item.get("updated_at") or "")[:10]
        rows.append((number, repo, title, url, status, updated))

    if not rows:
        return "No open source pull requests yet. Check back soon."

    lines = [
        "| Pull Request | Repository | Status | Last Updated |",
        "| :--- | :--- | :--- | :--- |",
    ]
    for number, repo, title, url, status, updated in rows:
        lines.append(
            f"| [#{number} {title}]({url}) | [{repo}](https://github.com/{repo}) | {status} | {updated} |"
        )
    return "\n".join(lines)


def update_readme(section: str) -> bool:
    text = README_PATH.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER), re.DOTALL
    )
    if not pattern.search(text):
        raise SystemExit(
            f"README markers {START_MARKER} / {END_MARKER} were not found in {README_PATH}"
        )
    replacement = f"{START_MARKER}\n{section}\n{END_MARKER}"
    new_text = pattern.sub(lambda _match: replacement, text, count=1)
    if new_text == text:
        print("README.md is already up to date.")
        return False
    README_PATH.write_text(new_text, encoding="utf-8")
    print("README.md updated with the latest open source contributions.")
    return True


def main() -> int:
    token = get_token()
    items = fetch_pull_requests(token)
    section = format_section(items)
    update_readme(section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
