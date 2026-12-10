import json

from typing import Optional

from pilot.classes import decision_reasons
from pilot.config import Config
from pilot.facts import CI_REVIEW, fetch_facts
from pilot.gate import merge_blockers, merge_method
from pilot.gh import GhError, GhRunner, gh_json, require_login

REVIEW_EVENTS = {"REQUEST_CHANGES", "COMMENT"}


def _post_review(gh: GhRunner, repo: str, number: int, payload: dict) -> dict:
    out = gh(["api", f"repos/{repo}/pulls/{number}/reviews", "--method", "POST", "--input", "-"], input=json.dumps(payload))
    return json.loads(out)


def relabel(gh: GhRunner, repo: str, number: int, login: str) -> None:
    require_login(gh, login)
    labels = [l["name"] for l in gh_json(gh, ["pr", "view", str(number), "-R", repo, "--json", "labels"])["labels"]]
    if CI_REVIEW in labels:
        gh(["pr", "edit", str(number), "-R", repo, "--remove-label", CI_REVIEW])
    gh(["pr", "edit", str(number), "-R", repo, "--add-label", CI_REVIEW])


def post_review(gh: GhRunner, repo: str, number: int, head: str, event: str, body: str, comments: list[dict], login: str) -> str:
    if event not in REVIEW_EVENTS:
        raise GhError(f"review event must be one of {sorted(REVIEW_EVENTS)}")
    require_login(gh, login)
    f = fetch_facts(gh, repo, number, login)
    if f.author == login:
        raise GhError("cannot review your own PR")
    if f.head != head:
        raise GhError("head moved since review")
    if any(r["commit"] == head for r in f.my_reviews):
        raise GhError("already reviewed this commit")
    payload = {
        "commit_id": head,
        "event": event,
        "body": body,
        "comments": [{"path": c["path"], "line": c["line"], "side": "RIGHT", "body": c["body"]} for c in comments],
    }
    return _post_review(gh, repo, number, payload).get("html_url", "")


def approve_and_merge(gh: GhRunner, repo: str, number: int, head: str, ci_bugs: int, follow_up: bool, admin: bool,
                      login: str, ci_comment_id: Optional[int], decision_approved: bool, size_limit: int = 1000) -> dict:
    require_login(gh, login)
    f = fetch_facts(gh, repo, number, login)
    own = f.author == login
    if admin and not own:
        raise GhError("admin bypass is only allowed on your own PR")
    blockers = merge_blockers(f, head, ci_bugs, follow_up, ci_comment_id)
    reasons = decision_reasons(f, Config(login=login, size_limit=size_limit))
    if reasons and not decision_approved:
        blockers.append("decision class needs Stefan's answer: " + ", ".join(reasons))
    if blockers:
        return {"merged": False, "approved": False, "blockers": blockers}
    if not own:
        _post_review(gh, repo, number, {"commit_id": head, "event": "APPROVE"})
    method = merge_method(gh_json(gh, ["api", f"repos/{repo}"]))
    args = ["pr", "merge", str(number), "-R", repo, f"--{method}", "--match-head-commit", head]
    if admin:
        args.append("--admin")
    try:
        gh(args)
    except GhError as e:
        return {"merged": False, "approved": not own, "blockers": [f"merge failed after approval: {e}"]}
    return {"merged": True, "method": method}
