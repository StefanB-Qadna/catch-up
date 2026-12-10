from dataclasses import asdict
from datetime import date, timedelta
from typing import Optional

from pilot.classes import PRFacts, decision_reasons
from pilot.config import Config
from pilot.gh import GhError, GhRunner, gh_json
from pilot.state import cached_result

CI_REVIEW = "claude-review"
CI_REVIEW_WORKFLOW = "claude-code-review.yml"
CI_REVIEW_BOT = "claude[bot]"
VIEW_FIELDS = "title,author,baseRefName,headRefOid,additions,deletions,files,labels,mergeable,mergeStateStatus,statusCheckRollup,latestReviews,url,isCrossRepository"


def list_open_prs(gh: GhRunner, repo: str) -> list[int]:
    rows = gh_json(gh, ["pr", "list", "-R", repo, "--state", "open", "--json", "number,isDraft", "--limit", "200"])
    return [r["number"] for r in rows if not r["isDraft"]]


def _check_row(row: dict) -> dict:
    if row.get("__typename") == "StatusContext":
        state = row.get("state", "")
        pending = state in {"PENDING", "EXPECTED"}
        return {"name": row.get("context", ""), "status": "PENDING" if pending else "COMPLETED", "conclusion": "" if pending else state}
    return {"name": row.get("name", ""), "status": row.get("status", ""), "conclusion": row.get("conclusion") or ""}


def _ci_review(runs: list[dict], comments: list[dict]) -> tuple[str, Optional[dict]]:
    if any(r["status"] != "completed" for r in runs):
        return "pending", None
    done = [r["created_at"] for r in runs if r["conclusion"] == "success"]
    if not done:
        return "missing", None
    started = min(done)
    posted = [c for c in comments if (c.get("user") or {}).get("login") == CI_REVIEW_BOT and c["created_at"] >= started]
    if not posted:
        return "missing", None
    return "done", max(posted, key=lambda c: c["created_at"])


def repo_context(gh: GhRunner, repo: str) -> dict:
    return {"default_branch": gh(["api", f"repos/{repo}", "--jq", ".default_branch"]).strip()}


def fetch_facts(gh: GhRunner, repo: str, number: int, login: str, ctx: Optional[dict] = None) -> PRFacts:
    ctx = ctx or repo_context(gh, repo)
    view = gh_json(gh, ["pr", "view", str(number), "-R", repo, "--json", VIEW_FIELDS])
    association = gh(["api", f"repos/{repo}/pulls/{number}", "--jq", ".author_association"]).strip()
    default_branch = ctx["default_branch"]
    reviews = gh_json(gh, ["api", f"repos/{repo}/pulls/{number}/reviews", "--paginate"])
    head = view["headRefOid"]
    runs = gh_json(gh, ["api", f"repos/{repo}/actions/workflows/{CI_REVIEW_WORKFLOW}/runs?head_sha={head}"])["workflow_runs"]
    comments = gh_json(gh, ["api", f"repos/{repo}/issues/{number}/comments", "--paginate"])
    ci_state, ci_comment = _ci_review(runs, comments)
    checks = [_check_row(r) for r in view.get("statusCheckRollup") or []]
    blocking = [
        r["author"]["login"] for r in view.get("latestReviews") or []
        if r["state"] == "CHANGES_REQUESTED" and r["author"]["login"] != login and not r["author"]["login"].endswith("[bot]")
    ]
    return PRFacts(
        repo=repo,
        number=number,
        title=view["title"],
        author=view["author"]["login"],
        author_association=association,
        is_fork=bool(view.get("isCrossRepository")),
        base=view["baseRefName"],
        default_branch=default_branch,
        head=head,
        additions=view["additions"],
        deletions=view["deletions"],
        files=[f["path"] for f in view.get("files") or []],
        labels=[l["name"] for l in view.get("labels") or []],
        mergeable=view["mergeable"],
        checks=[c for c in checks if c["name"] != CI_REVIEW],
        ci_review=ci_state,
        my_reviews=[
            {"commit": r["commit_id"], "state": r["state"], "at": r["submitted_at"]}
            for r in reviews if (r.get("user") or {}).get("login") == login
        ],
        other_blocking_reviewers=blocking,
        url=view["url"],
        merge_state=view.get("mergeStateStatus") or "UNKNOWN",
        ci_comment_id=ci_comment["id"] if ci_comment else None,
        ci_must_fix=bool(ci_comment) and ci_comment["body"].lstrip().lower().startswith("## must fix"),
        ci_comment_body=ci_comment["body"] if ci_comment else "",
    )


def triage(f: PRFacts, state: dict) -> str:
    if any(r["commit"] == f.head for r in f.my_reviews):
        return "reviewed"
    if cached_result(state, f.repo, f.number, f.head):
        return "cached"
    if f.my_reviews:
        return "follow_up"
    return "full"


def last_review_commit(f: PRFacts) -> Optional[str]:
    if not f.my_reviews:
        return None
    return max(f.my_reviews, key=lambda r: r["at"] or "")["commit"]


def merged_since(gh: GhRunner, repo: str, since: str) -> list[dict]:
    return gh_json(gh, ["pr", "list", "-R", repo, "--state", "merged", "--search", f"merged:>={since}",
                        "--json", "number,title,author,mergedAt,url", "--limit", "200"])


def gather(gh: GhRunner, cfg: Config, state: dict, repo_filter: Optional[str], today: str) -> dict:
    since = state.get("lastRun") or (date.fromisoformat(today) - timedelta(days=cfg.first_run_days)).isoformat()
    repos = [r for r in cfg.repos if repo_filter is None or r.split("/", 1)[1] == repo_filter]
    out = {"date": today, "since": since, "repos": []}
    for repo in repos:
        entry = {"repo": repo, "prs": [], "merged": []}
        try:
            numbers = list_open_prs(gh, repo)
            ctx = repo_context(gh, repo) if numbers else None
            for number in numbers:
                f = fetch_facts(gh, repo, number, cfg.login, ctx)
                entry["prs"].append({
                    "facts": asdict(f),
                    "triage": triage(f, state),
                    "decision_reasons": decision_reasons(f, cfg),
                    "last_review_commit": last_review_commit(f),
                })
            entry["merged"] = merged_since(gh, repo, since)
        except (GhError, ValueError, KeyError, TypeError) as e:
            entry = {"repo": repo, "error": f"{type(e).__name__}: {e}" if not isinstance(e, GhError) else str(e), "prs": [], "merged": []}
        out["repos"].append(entry)
    return out
