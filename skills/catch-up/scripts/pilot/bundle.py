import json
from pathlib import Path, PurePosixPath
from typing import Optional

from pilot.gh import GhError, GhRunner, gh_json

RAW = ["-H", "Accept: application/vnd.github.raw"]
DIFF = ["-H", "Accept: application/vnd.github.diff"]
MAX_FILE_BYTES = 300_000


def _safe(path: str) -> bool:
    parts = PurePosixPath(path).parts
    return bool(parts) and ".." not in parts and not path.startswith("/")


def _raw(gh: GhRunner, repo: str, path: str, head: str) -> Optional[str]:
    try:
        return gh(["api", *RAW, f"repos/{repo}/contents/{path}?ref={head}"])
    except GhError:
        return None


def _write(out: Path, rel: str, text: str) -> None:
    target = out / rel
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text)


def _claude_md_dirs(files: list[str]) -> list[str]:
    dirs = {""}
    for path in files:
        parts = PurePosixPath(path).parts[:-1]
        for i in range(1, len(parts) + 1):
            dirs.add("/".join(parts[:i]))
    return sorted(dirs)


def bundle(gh: GhRunner, repo: str, number: int, head: str, out: Path, since: Optional[str]) -> dict:
    view = gh_json(gh, ["pr", "view", str(number), "-R", repo, "--json", "title,body,author,files,headRefOid"])
    if view["headRefOid"] != head:
        raise GhError("head moved since gather")
    out = Path(out).expanduser()
    out.mkdir(parents=True, exist_ok=True)
    files = [f["path"] for f in view.get("files") or [] if _safe(f["path"])]
    _write(out, "pr.json", json.dumps({"title": view["title"], "body": view.get("body") or "",
                                       "author": view["author"]["login"], "files": files}, indent=2))
    _write(out, "diff.patch", gh(["pr", "diff", str(number), "-R", repo]))
    _write(out, "issue-comments.json", gh(["api", f"repos/{repo}/issues/{number}/comments", "--paginate"]))
    _write(out, "review-comments.json", gh(["api", f"repos/{repo}/pulls/{number}/comments", "--paginate"]))
    _write(out, "reviews.json", gh(["api", f"repos/{repo}/pulls/{number}/reviews", "--paginate"]))
    rules = []
    for d in _claude_md_dirs(files):
        rel = f"{d}/CLAUDE.md" if d else "CLAUDE.md"
        text = _raw(gh, repo, rel, head)
        if text is not None:
            _write(out / "claude-md", rel, text)
            rules.append(rel)
    copied = []
    for path in files:
        text = _raw(gh, repo, path, head)
        if text is not None and len(text.encode()) <= MAX_FILE_BYTES:
            _write(out / "files", path, text)
            copied.append(path)
    if since:
        _write(out, "compare.patch", gh(["api", *DIFF, f"repos/{repo}/compare/{since}...{head}"]))
    return {"out": str(out), "claude_md": rules, "files": copied}
