import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "skills" / "catch-up" / "scripts"))

from pilot.gh import GhError


class FakeGh:
    def __init__(self, responses=None):
        self.responses = dict(responses or {})
        self.calls = []
        self.inputs = []

    def __call__(self, args, input=None):
        key = " ".join(args)
        self.calls.append(key)
        self.inputs.append(input)
        if key not in self.responses:
            raise GhError(f"unexpected gh call: {key}")
        value = self.responses[key]
        if isinstance(value, Exception):
            raise value
        return value


def make_facts(**overrides):
    from pilot.classes import PRFacts
    base = dict(
        repo="Valorpix/contacto", number=1, title="Fix home screen", author="ionel",
        author_association="MEMBER", is_fork=False, base="main", default_branch="main",
        head="abc123", additions=20, deletions=20, files=["mobile/src/screens/Home.tsx"],
        labels=[], mergeable="MERGEABLE",
        checks=[{"name": "test", "status": "COMPLETED", "conclusion": "SUCCESS"}],
        ci_review="done", my_reviews=[], other_blocking_reviewers=[],
        url="https://github.com/Valorpix/contacto/pull/1",
        merge_state="CLEAN", ci_comment_id=900, ci_must_fix=False, ci_comment_body="",
    )
    base.update(overrides)
    return PRFacts(**base)
