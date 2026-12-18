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


def fetch_pr_counts(token: str | None) -> tuple[int, int]:
    counts = []
    for qualifier in ("is:merged", "is:open"):
        query = urllib.parse.urlencode(
            {
                "q": f"author:{USERNAME} type:pr -user:{USERNAME} {qualifier}",
                "per_page": 1,
            }
        )
        url = f"{API_URL}?{query}"
        data = None
        if token:
            try:
                data = github_get(url, token)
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
        if data is None:
            try:
                data = github_get(url, None)
            except urllib.error.HTTPError as error:
                body = error.read().decode("utf-8", errors="replace")
                raise SystemExit(
                    f"GitHub API request failed with HTTP {error.code}: {body[:300]}"
                ) from error
        counts.append(int(data.get("total_count", 0)))
    return counts[0], counts[1]


def format_section(merged_count: int, open_count: int) -> str:
    total = merged_count + open_count
    return f"**{total}** external PRs (**{merged_count}** merged, **{open_count}** open)<br/>"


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
    merged_count, open_count = fetch_pr_counts(token)
    section = format_section(merged_count, open_count)
    update_readme(section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
