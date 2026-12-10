from dataclasses import dataclass, field
from typing import Optional

from pilot.config import Config

TRUSTED = {"MEMBER", "OWNER", "COLLABORATOR"}
DATABASE_MARKERS = ("supabase/migrations/", "migrations/", "rls", "policy", "schema.prisma")
SENSITIVE_MARKERS = ("auth", "payment", "billing", "stripe", "revenuecat", "secret", ".env")
BUILD_MARKERS = (
    ".github/", "eas.json", "app.json", "app.config.", "dockerfile", "docker-compose", "terraform/", "deploy/",
    "makefile", "config.toml", "package.json", "package-lock.json", "bun.lock", "yarn.lock", "pnpm-lock",
)


@dataclass
class PRFacts:
    repo: str
    number: int
    title: str
    author: str
    author_association: str
    is_fork: bool
    base: str
    default_branch: str
    head: str
    additions: int
    deletions: int
    files: list[str]
    labels: list[str]
    mergeable: str
    checks: list[dict]
    ci_review: str
    my_reviews: list[dict] = field(default_factory=list)
    other_blocking_reviewers: list[str] = field(default_factory=list)
    url: str = ""
    merge_state: str = "UNKNOWN"
    ci_comment_id: Optional[int] = None
    ci_must_fix: bool = False
    ci_comment_body: str = ""


def _any_path(files: list[str], markers: tuple[str, ...]) -> bool:
    return any(marker in path.lower() for path in files for marker in markers)


def decision_reasons(f: PRFacts, cfg: Config) -> list[str]:
    reasons = []
    if f.author == cfg.login:
        reasons.append("your own PR")
    if f.is_fork or f.author_association not in TRUSTED:
        reasons.append("from a fork or a non-member")
    size = f.additions + f.deletions
    if size >= cfg.size_limit:
        reasons.append(f"large: {size} lines")
    if _any_path(f.files, DATABASE_MARKERS) or any(p.lower().endswith(".sql") for p in f.files):
        reasons.append("database")
    if _any_path(f.files, SENSITIVE_MARKERS):
        reasons.append("auth, payments or secrets")
    if _any_path(f.files, BUILD_MARKERS) or f.title.lower().startswith("release"):
        reasons.append("build, CI or release config")
    return reasons
