import json
import unittest

from tests.helpers import FakeGh, make_facts
from pilot.config import Config
from pilot.facts import fetch_facts, gather, last_review_commit, list_open_prs, triage
from pilot.gh import GhError
from pilot.state import record_result

REPO = "Valorpix/contacto"
HEAD = "18c548da"
VIEW = "pr view 632 -R Valorpix/contacto --json title,author,baseRefName,headRefOid,additions,deletions,files,labels,mergeable,mergeStateStatus,statusCheckRollup,latestReviews,url,isCrossRepository"
RUNS = f"api repos/Valorpix/contacto/actions/workflows/claude-code-review.yml/runs?head_sha={HEAD}"
ISSUE_COMMENTS = "api repos/Valorpix/contacto/issues/632/comments --paginate"


def view_json(**overrides):
    data = {
        "title": "fix(rls): close the open crm policies",
        "author": {"login": "Steze06", "is_bot": False},
        "baseRefName": "main",
        "headRefOid": HEAD,
        "additions": 231,
        "deletions": 0,
        "files": [{"path": "supabase/migrations/1.sql"}, {"path": "docs/x.md"}],
        "labels": [{"name": "claude-review"}],
        "mergeable": "MERGEABLE",
        "statusCheckRollup": [
            {"__typename": "CheckRun", "name": "verify + e2e", "status": "COMPLETED", "conclusion": "SUCCESS"},
            {"__typename": "StatusContext", "context": "vercel", "state": "SUCCESS"},
            {"__typename": "CheckRun", "name": "claude-review", "status": "COMPLETED", "conclusion": "SUCCESS"},
        ],
        "latestReviews": [
            {"author": {"login": "henrikgruber"}, "state": "CHANGES_REQUESTED"},
            {"author": {"login": "StefanB-Qadna"}, "state": "CHANGES_REQUESTED"},
            {"author": {"login": "copilot[bot]"}, "state": "CHANGES_REQUESTED"},
            {"author": {"login": "georgiana-m07"}, "state": "APPROVED"},
        ],
        "url": "https://github.com/Valorpix/contacto/pull/632",
        "isCrossRepository": False,
        "mergeStateStatus": "CLEAN",
    }
    data.update(overrides)
    return json.dumps(data)


def ci_comment(cid=900, body="## Suggestions (non-blocking)\n\n- nit", at="2026-12-10T09:05:00Z", user="claude[bot]"):
    return {"id": cid, "user": {"login": user}, "created_at": at, "body": body}


def pr_gh(view=None, runs=None, reviews=None, comments=None):
    return FakeGh({
        VIEW: view or view_json(),
        "api repos/Valorpix/contacto/pulls/632 --jq .author_association": "COLLABORATOR\n",
        "api repos/Valorpix/contacto --jq .default_branch": "main\n",
        "api repos/Valorpix/contacto/pulls/632/reviews --paginate": json.dumps(reviews if reviews is not None else [
            {"user": {"login": "StefanB-Qadna"}, "commit_id": "old1", "state": "CHANGES_REQUESTED", "submitted_at": "2026-12-08T10:00:00Z"},
            {"user": {"login": "henrikgruber"}, "commit_id": "old1", "state": "COMMENTED", "submitted_at": "2026-12-08T11:00:00Z"},
        ]),
        RUNS: json.dumps({"workflow_runs": runs if runs is not None else [{"status": "completed", "conclusion": "success", "created_at": "2026-12-10T09:00:00Z"}]}),
        ISSUE_COMMENTS: json.dumps(comments if comments is not None else [ci_comment()]),
    })


class ListTests(unittest.TestCase):
    def test_drafts_dropped(self):
        gh = FakeGh({"pr list -R Valorpix/contacto --state open --json number,isDraft --limit 200":
                     json.dumps([{"number": 1, "isDraft": False}, {"number": 2, "isDraft": True}])})
        self.assertEqual(list_open_prs(gh, REPO), [1])


class FactsTests(unittest.TestCase):
    def test_facts_from_fixture(self):
        f = fetch_facts(pr_gh(), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.head, HEAD)
        self.assertEqual(f.files, ["supabase/migrations/1.sql", "docs/x.md"])
        self.assertEqual(f.author, "Steze06")
        self.assertEqual(f.author_association, "COLLABORATOR")
        self.assertEqual(f.default_branch, "main")
        self.assertEqual(f.labels, ["claude-review"])
        self.assertEqual(f.ci_review, "done")
        self.assertEqual([c["name"] for c in f.checks], ["verify + e2e", "vercel"])
        self.assertEqual(f.checks[1], {"name": "vercel", "status": "COMPLETED", "conclusion": "SUCCESS"})
        self.assertEqual(f.my_reviews, [{"commit": "old1", "state": "CHANGES_REQUESTED", "at": "2026-12-08T10:00:00Z"}])

    def test_ci_review_missing_when_no_row(self):
        f = fetch_facts(pr_gh(runs=[]), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.ci_review, "missing")

    def test_ci_review_skipped_counts_as_missing(self):
        f = fetch_facts(pr_gh(runs=[{"status": "completed", "conclusion": "skipped", "created_at": "2026-12-10T09:00:00Z"}]), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.ci_review, "missing")

    def test_ci_review_pending(self):
        f = fetch_facts(pr_gh(runs=[{"status": "in_progress", "conclusion": None, "created_at": "2026-12-10T09:00:00Z"}]), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.ci_review, "pending")

    def test_ci_comment_found_after_run(self):
        comments = [ci_comment(cid=1, at="2026-12-10T08:00:00Z", body="## Must fix\n\n- old"), ci_comment(cid=2)]
        f = fetch_facts(pr_gh(comments=comments), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.ci_comment_id, 2)
        self.assertFalse(f.ci_must_fix)

    def test_ci_must_fix_detected(self):
        f = fetch_facts(pr_gh(comments=[ci_comment(body="## Must fix\n\n- symlink committed")]), REPO, 632, "StefanB-Qadna")
        self.assertTrue(f.ci_must_fix)
        self.assertIn("symlink", f.ci_comment_body)

    def test_ci_review_without_comment_is_missing(self):
        old = ci_comment(at="2026-12-10T08:00:00Z")
        human = ci_comment(cid=5, user="henrikgruber")
        f = fetch_facts(pr_gh(comments=[old, human]), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.ci_review, "missing")
        self.assertIsNone(f.ci_comment_id)

    def test_merge_state_read(self):
        f = fetch_facts(pr_gh(view=view_json(mergeStateStatus="BEHIND")), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.merge_state, "BEHIND")

    def test_pending_status_context(self):
        view = view_json(statusCheckRollup=[{"__typename": "StatusContext", "context": "vercel", "state": "PENDING"}])
        f = fetch_facts(pr_gh(view=view), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.checks, [{"name": "vercel", "status": "PENDING", "conclusion": ""}])

    def test_other_blocking_ignores_me_and_bots(self):
        f = fetch_facts(pr_gh(), REPO, 632, "StefanB-Qadna")
        self.assertEqual(f.other_blocking_reviewers, ["henrikgruber"])


class TriageTests(unittest.TestCase):
    def state(self):
        return {"lastRun": None, "results": {}}

    def test_triage_reviewed(self):
        f = make_facts(head="h2", my_reviews=[{"commit": "h2", "state": "COMMENTED", "at": "t"}])
        self.assertEqual(triage(f, self.state()), "reviewed")

    def test_triage_cached(self):
        s = self.state()
        record_result(s, "Valorpix/contacto", 1, "abc123", "decision", "2026-12-10")
        self.assertEqual(triage(make_facts(), s), "cached")

    def test_triage_follow_up(self):
        f = make_facts(my_reviews=[{"commit": "old", "state": "CHANGES_REQUESTED", "at": "t"}])
        self.assertEqual(triage(f, self.state()), "follow_up")

    def test_triage_full(self):
        self.assertEqual(triage(make_facts(), self.state()), "full")

    def test_last_review_commit_is_newest(self):
        f = make_facts(my_reviews=[
            {"commit": "a", "state": "COMMENTED", "at": "2026-12-01T00:00:00Z"},
            {"commit": "b", "state": "COMMENTED", "at": "2026-12-05T00:00:00Z"},
        ])
        self.assertEqual(last_review_commit(f), "b")
        self.assertIsNone(last_review_commit(make_facts()))


def gather_gh(fail_repo=None):
    responses = {}
    for repo in ["Valorpix/contacto", "QA-DNA/onebdo"]:
        key = f"pr list -R {repo} --state open --json number,isDraft --limit 200"
        responses[key] = GhError("Could not resolve to a Repository") if repo == fail_repo else "[]"
        responses[f"pr list -R {repo} --state merged --search merged:>=2026-12-03 --json number,title,author,mergedAt,url --limit 200"] = "[]"
    return FakeGh(responses)


class GatherTests(unittest.TestCase):
    cfg = Config(repos=["Valorpix/contacto", "QA-DNA/onebdo"])

    def test_since_uses_first_run_window(self):
        out = gather(gather_gh(), self.cfg, {"lastRun": None, "results": {}}, None, "2026-12-10")
        self.assertEqual(out["since"], "2026-12-03")

    def test_since_uses_last_run(self):
        gh = gather_gh()
        for repo in self.cfg.repos:
            gh.responses[f"pr list -R {repo} --state merged --search merged:>=2026-12-09 --json number,title,author,mergedAt,url --limit 200"] = "[]"
        out = gather(gh, self.cfg, {"lastRun": "2026-12-09", "results": {}}, None, "2026-12-10")
        self.assertEqual(out["since"], "2026-12-09")

    def test_repo_filter(self):
        out = gather(gather_gh(), self.cfg, {"lastRun": None, "results": {}}, "onebdo", "2026-12-10")
        self.assertEqual([r["repo"] for r in out["repos"]], ["QA-DNA/onebdo"])

    def test_repo_lookups_once_per_repo(self):
        gh = pr_gh()
        gh.responses["pr list -R Valorpix/contacto --state open --json number,isDraft --limit 200"] = json.dumps(
            [{"number": 632, "isDraft": False}, {"number": 632, "isDraft": False}])
        gh.responses["pr list -R Valorpix/contacto --state merged --search merged:>=2026-12-03 --json number,title,author,mergedAt,url --limit 200"] = "[]"
        gather(gh, Config(repos=[REPO]), {"lastRun": None, "results": {}}, None, "2026-12-10")
        self.assertEqual(gh.calls.count("api repos/Valorpix/contacto --jq .default_branch"), 1)
        self.assertEqual(gh.calls.count("api repos/Valorpix/contacto/actions/workflows/claude-code-review.yml/runs?head_sha=" + HEAD), 2)

    def test_unexpected_error_is_reported_per_repo(self):
        gh = gather_gh()
        gh.responses["pr list -R Valorpix/contacto --state open --json number,isDraft --limit 200"] = "not json"
        out = gather(gh, self.cfg, {"lastRun": None, "results": {}}, None, "2026-12-10")
        self.assertIn("error", out["repos"][0])
        self.assertNotIn("error", out["repos"][1])

    def test_unreadable_repo_is_reported(self):
        out = gather(gather_gh(fail_repo="Valorpix/contacto"), self.cfg, {"lastRun": None, "results": {}}, None, "2026-12-10")
        bad, good = out["repos"]
        self.assertIn("Could not resolve", bad["error"])
        self.assertEqual(bad["prs"], [])
        self.assertNotIn("error", good)


if __name__ == "__main__":
    unittest.main()
