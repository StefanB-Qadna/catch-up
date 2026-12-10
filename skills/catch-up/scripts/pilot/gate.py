from typing import Optional

from pilot.classes import TRUSTED, PRFacts

GREEN = {"SUCCESS", "SKIPPED", "NEUTRAL"}


def ci_review_required(f: PRFacts, follow_up: bool) -> bool:
    return not follow_up and not f.is_fork and f.author_association in TRUSTED


def merge_blockers(f: PRFacts, reviewed_head: str, ci_bugs: int, follow_up: bool, ci_comment_id: Optional[int]) -> list[str]:
    reasons = []
    if f.head != reviewed_head:
        reasons.append("head moved since review")
    if f.base != f.default_branch:
        reasons.append(f"base is {f.base}, not {f.default_branch}")
    if f.mergeable == "UNKNOWN":
        reasons.append("mergeability unknown")
    elif f.mergeable != "MERGEABLE" or f.merge_state == "DIRTY":
        reasons.append("conflicts")
    if f.merge_state == "BEHIND":
        reasons.append("branch is behind its base")
    if not f.checks:
        reasons.append("no CI checks")
    else:
        red = [c["name"] for c in f.checks if c["status"] != "COMPLETED" or c["conclusion"] not in GREEN]
        if red:
            reasons.append("CI not green: " + ", ".join(red))
    if ci_review_required(f, follow_up):
        if f.ci_review != "done":
            reasons.append(f"CI review {f.ci_review}")
        elif ci_comment_id != f.ci_comment_id:
            reasons.append("CI review comment not checked by the reviewer")
    if ci_bugs > 0:
        reasons.append(f"CI review found {ci_bugs} bugs")
    if f.other_blocking_reviewers:
        reasons.append("changes requested by " + ", ".join(f.other_blocking_reviewers))
    return reasons


def merge_method(repo_json: dict) -> str:
    if repo_json.get("allow_squash_merge"):
        return "squash"
    if repo_json.get("allow_merge_commit"):
        return "merge"
    return "rebase"
