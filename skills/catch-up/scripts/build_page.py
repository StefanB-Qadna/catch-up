#!/usr/bin/env python3
import json
import sys
from pathlib import Path

TEMPLATE = Path(__file__).resolve().parent.parent / "assets" / "template.html"
DECISION_FIELDS = ("repo", "number", "url", "title", "what", "why", "question", "recommendation")
LISTS = ("decisions", "people", "yours", "done", "waitingAuthors", "waitingChecks", "errors")


def fail(msg):
    sys.exit(f"build_page: {msg}")


def check_url(where, row):
    if not str(row.get("url", "")).startswith("https://github.com/"):
        fail(f"{where}: url must start with https://github.com/")


def check(data):
    meta = data.get("meta") or fail("missing meta")
    for key in ("date", "scope"):
        if not meta.get(key):
            fail(f"meta.{key} is required")
    for name in LISTS:
        data.setdefault(name, [])
        if not isinstance(data[name], list):
            fail(f"{name} must be a list")
    for d in data["decisions"]:
        for key in DECISION_FIELDS:
            if d.get(key) in (None, ""):
                fail(f"decision {d.get('repo', '?')}#{d.get('number', '?')}: {key} is required")
        check_url(f"decision {d['repo']}#{d['number']}", d)
    for name in ("yours", "done", "waitingAuthors", "waitingChecks"):
        for row in data[name]:
            check_url(f"{name} {row.get('repo', '?')}#{row.get('number', '?')}", row)


def main():
    if len(sys.argv) != 3:
        fail("usage: build_page.py <data.json> <out.html>")
    data = json.loads(Path(sys.argv[1]).expanduser().read_text())
    check(data)
    payload = json.dumps(data, ensure_ascii=False).replace("</", "<\\/").replace("<!--", "<\\!--")
    scope = data["meta"]["scope"]
    title = "PR catch-up" if scope == "all" else f"{scope} catch-up"
    html = TEMPLATE.read_text().replace("__TITLE__", title).replace("__DATA__", payload)
    out = Path(sys.argv[2]).expanduser()
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html)
    print(out)


if __name__ == "__main__":
    main()
