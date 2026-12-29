#!/usr/bin/env python3
"""Fetch the top 100 GitHub repositories by total stars and build the static dashboard."""

from __future__ import annotations

import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DOCS_DIR = ROOT / "docs"
DATA_FILE = DOCS_DIR / "data.json"
HISTORY_FILE = DOCS_DIR / "history.json"
TEMPLATE_FILE = ROOT / "web" / "template.html"
OUTPUT_HTML = DOCS_DIR / "index.html"

API_URL = "https://api.github.com/search/repositories"
QUERY = "stars:>1000"
PER_PAGE = 100
BEIJING = timezone(timedelta(hours=8))


def github_get(url: str) -> dict:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "github-top100-dashboard",
    }
    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
    if token:
        headers["Authorization"] = f"Bearer {token}"

    last_error: Exception | None = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(request, timeout=30) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            last_error = error
            if error.code in (403, 429):
                reset = error.headers.get("X-RateLimit-Reset")
                hint = ""
                if reset and reset.isdigit():
                    hint = " reset=" + datetime.fromtimestamp(int(reset), timezone.utc).isoformat()
                print(f"GitHub API rate limited (HTTP {error.code}).{hint}", file=sys.stderr)
            else:
                print(f"GitHub API error (HTTP {error.code}): {error.reason}", file=sys.stderr)
            if error.code < 500 and error.code not in (429,):
                break
            time.sleep(2 * (attempt + 1))
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
            last_error = error
            print(f"Fetch attempt {attempt + 1} failed: {error}", file=sys.stderr)
            time.sleep(2 * (attempt + 1))

    raise SystemExit(f"Unable to fetch GitHub data: {last_error}")


def load_json(path: Path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return default


def normalize(item: dict, rank: int) -> dict:
    license_info = item.get("license") or {}
    license_id = license_info.get("spdx_id") or ""
    if license_id in ("NOASSERTION", "OTHER"):
        license_id = ""

    return {
        "rank": rank,
        "id": item.get("id"),
        "name": item.get("name") or "",
        "full_name": item.get("full_name") or "",
        "owner": (item.get("owner") or {}).get("login") or "",
        "url": item.get("html_url") or "",
        "avatar": (item.get("owner") or {}).get("avatar_url") or "",
        "description": (item.get("description") or "").strip(),
        "language": item.get("language") or "",
        "stars": int(item.get("stargazers_count") or 0),
        "forks": int(item.get("forks_count") or 0),
        "issues": int(item.get("open_issues_count") or 0),
        "topics": list((item.get("topics") or [])[:5]),
        "license": license_id,
        "archived": bool(item.get("archived")),
        "created_at": item.get("created_at"),
        "updated_at": item.get("updated_at"),
        "pushed_at": item.get("pushed_at"),
    }


def main() -> None:
    DOCS_DIR.mkdir(parents=True, exist_ok=True)

    query = urllib.parse.urlencode(
        {"q": QUERY, "sort": "stars", "order": "desc", "per_page": PER_PAGE, "page": 1}
    )
    payload = github_get(f"{API_URL}?{query}")

    raw_items = payload.get("items") or []
    if len(raw_items) < PER_PAGE:
        raise SystemExit(f"Expected {PER_PAGE} repositories, got {len(raw_items)}")

    raw_items = sorted(raw_items, key=lambda item: int(item.get("stargazers_count") or 0), reverse=True)
    raw_items = raw_items[:PER_PAGE]

    now = datetime.now(timezone.utc)
    today_cn = now.astimezone(BEIJING).date().isoformat()

    history = load_json(HISTORY_FILE, {})
    if not isinstance(history, dict):
        history = {}

    # Compare against the most recent snapshot before today.
    previous_dates = sorted(date for date in history if date < today_cn)
    base_date = previous_dates[-1] if previous_dates else None
    base_stars = history.get(base_date, {}) if base_date else {}

    items = []
    for rank, raw in enumerate(raw_items, start=1):
        item = normalize(raw, rank)
        previous = base_stars.get(item["full_name"])
        item["delta"] = (item["stars"] - previous) if isinstance(previous, int) else None
        items.append(item)

    # Keep a rolling 31-day snapshot history for future growth-based rankings.
    history[today_cn] = {item["full_name"]: item["stars"] for item in items}
    keep_dates = sorted(history)[-31:]
    history = {date: history[date] for date in keep_dates}

    data = {
        "generated_at": now.isoformat(timespec="seconds").replace("+00:00", "Z"),
        "generated_date_cn": now.astimezone(BEIJING).strftime("%Y-%m-%d"),
        "delta_base": base_date,
        "query": QUERY,
        "total_count": int(payload.get("total_count") or 0),
        "count": len(items),
        "items": items,
    }

    DATA_FILE.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    HISTORY_FILE.write_text(json.dumps(history, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")

    template = TEMPLATE_FILE.read_text(encoding="utf-8")
    if "__TOP100_DATA__" not in template:
        raise SystemExit("Template is missing the __TOP100_DATA__ placeholder")
    embedded = json.dumps(data, ensure_ascii=False, separators=(",", ":"))
    embedded = embedded.replace("<", "\\u003c").replace("\u2028", "\\u2028").replace("\u2029", "\\u2029")
    OUTPUT_HTML.write_text(template.replace("__TOP100_DATA__", embedded), encoding="utf-8")

    top = items[0]
    print(f"Updated {len(items)} repositories at {data['generated_at']}")
    print(f"Top 1: {top['full_name']} ({top['stars']:,} stars)")
    print(f"Delta base: {base_date or 'none (first snapshot)'}")
    print(f"Wrote: {DATA_FILE.relative_to(ROOT)}, {OUTPUT_HTML.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
