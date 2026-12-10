import json
import unittest

from tests.test_facts import HEAD, VIEW, pr_gh, view_json
from pilot.act import approve_and_merge, post_review, relabel
from pilot.gh import GhError

LOGIN = "StefanB-Qadna"
WHO = "api user --jq .login"
POST_REVIEW = "api repos/Valorpix/contacto/pulls/632/reviews --method POST --input -"
REPO_JSON = "api repos/Valorpix/contacto"
MERGE = f"pr merge 632 -R Valorpix/contacto --squash --match-head-commit {HEAD}"


def act_gh(view=None, reviews=None, login=LOGIN):
    gh = pr_gh(view=view, reviews=reviews)
    gh.responses[WHO] = login + "\n"
    gh.responses[POST_REVIEW] = json.dumps({"html_url": "https://github.com/Valorpix/contacto/pull/632#pullrequestreview-1"})
    gh.responses[REPO_JSON] = json.dumps({"allow_squash_merge": True, "allow_merge_commit": True, "allow_rebase_merge": False})
    gh.responses[MERGE] = ""
    gh.responses[MERGE + " --admin"] = ""
    return gh


def merge_call(gh, admin=False, decision=False, ci_comment_id=900, head=HEAD):
    return approve_and_merge(gh, "Valorpix/contacto", 632, head, 0, False, admin, LOGIN, ci_comment_id, decision)


def clean_view(**overrides):
    base = dict(latestReviews=[], files=[{"path": "mobile/src/Home.tsx"}])
    base.update(overrides)
    return view_json(**base)


def writes(gh):
    return [c for c in gh.calls if c.startswith("pr merge") or "--method POST" in c or c.startswith("pr edit")]


class ReviewTests(unittest.TestCase):
    def test_review_refuses_same_commit(self):
        gh = act_gh(reviews=[{"user": {"login": LOGIN}, "commit_id": HEAD, "state": "COMMENTED", "submitted_at": "t"}])
        with self.assertRaises(GhError) as ctx:
            post_review(gh, "Valorpix/contacto", 632, HEAD, "COMMENT", "x", [], LOGIN)
        self.assertIn("already reviewed this commit", str(ctx.exception))
        self.assertEqual(writes(gh), [])

    def test_review_refuses_own_pr(self):
        gh = act_gh(view=view_json(author={"login": LOGIN}))
        with self.assertRaises(GhError):
            post_review(gh, "Valorpix/contacto", 632, HEAD, "COMMENT", "x", [], LOGIN)
        self.assertEqual(writes(gh), [])

    def test_review_refuses_moved_head(self):
        gh = act_gh()
        with self.assertRaises(GhError):
            post_review(gh, "Valorpix/contacto", 632, "stale", "COMMENT", "x", [], LOGIN)
        self.assertEqual(writes(gh), [])

    def test_review_payload_has_commit_id_and_lines(self):
        gh = act_gh()
        url = post_review(gh, "Valorpix/contacto", 632, HEAD, "REQUEST_CHANGES", "Two things before merge.",
                          [{"path": "a.ts", "line": 12, "body": "This drops the tombstone."}], LOGIN)
        self.assertTrue(url.endswith("pullrequestreview-1"))
        payload = json.loads(gh.inputs[gh.calls.index(POST_REVIEW)])
        self.assertEqual(payload["commit_id"], HEAD)
        self.assertEqual(payload["event"], "REQUEST_CHANGES")
        self.assertEqual(payload["comments"], [{"path": "a.ts", "line": 12, "side": "RIGHT", "body": "This drops the tombstone."}])

    def test_review_rejects_unknown_event(self):
        with self.assertRaises(GhError):
            post_review(act_gh(), "Valorpix/contacto", 632, HEAD, "APPROVE", "x", [], LOGIN)


class MergeTests(unittest.TestCase):
    def test_merge_uses_match_head_commit(self):
        gh = act_gh(view=clean_view())
        result = merge_call(gh)
        self.assertEqual(result, {"merged": True, "method": "squash"})
        self.assertIn(MERGE, gh.calls)
        approval = json.loads(gh.inputs[gh.calls.index(POST_REVIEW)])
        self.assertEqual((approval["event"], approval["commit_id"]), ("APPROVE", HEAD))
        self.assertLess(gh.calls.index(POST_REVIEW), gh.calls.index(MERGE))

    def test_merge_blocked_returns_blockers_and_makes_no_write_call(self):
        gh = act_gh(view=clean_view(mergeable="CONFLICTING"))
        result = merge_call(gh)
        self.assertFalse(result["merged"])
        self.assertIn("conflicts", result["blockers"])
        self.assertEqual(writes(gh), [])

    def test_merge_blocked_by_moved_head(self):
        gh = act_gh(view=clean_view())
        result = merge_call(gh, head="stale")
        self.assertIn("head moved since review", result["blockers"])
        self.assertEqual(writes(gh), [])

    def test_own_pr_merges_with_admin_and_no_approval(self):
        gh = act_gh(view=clean_view(author={"login": LOGIN}))
        result = merge_call(gh, admin=True, decision=True)
        self.assertTrue(result["merged"])
        self.assertIn(MERGE + " --admin", gh.calls)
        self.assertNotIn(POST_REVIEW, gh.calls)

    def test_decision_class_needs_explicit_flag(self):
        gh = act_gh(view=clean_view(files=[{"path": "supabase/migrations/1.sql"}]))
        result = merge_call(gh)
        self.assertFalse(result["merged"])
        self.assertIn("decision class needs Stefan's answer: database", result["blockers"])
        self.assertEqual(writes(gh), [])

    def test_decision_class_merges_with_flag(self):
        gh = act_gh(view=clean_view(files=[{"path": "supabase/migrations/1.sql"}]))
        self.assertTrue(merge_call(gh, decision=True)["merged"])

    def test_merge_failure_after_approval_is_reported(self):
        gh = act_gh(view=clean_view())
        gh.responses[MERGE] = GhError("Required status check is expected")
        result = merge_call(gh)
        self.assertEqual(result["merged"], False)
        self.assertTrue(result["approved"])
        self.assertIn("merge failed after approval: Required status check is expected", result["blockers"])

    def test_admin_on_others_pr_raises(self):
        gh = act_gh(view=clean_view())
        with self.assertRaises(GhError):
            merge_call(gh, admin=True)
        self.assertEqual(writes(gh), [])

    def test_wrong_login_blocks_all_writes(self):
        gh = act_gh(view=clean_view(), login="PeterStoica")
        for call in (
            lambda: merge_call(gh),
            lambda: post_review(gh, "Valorpix/contacto", 632, HEAD, "COMMENT", "x", [], LOGIN),
            lambda: relabel(gh, "Valorpix/contacto", 632, LOGIN),
        ):
            with self.assertRaises(GhError):
                call()
        self.assertEqual(writes(gh), [])


class RelabelTests(unittest.TestCase):
    def label_gh(self, labels):
        gh = act_gh()
        gh.responses["pr view 632 -R Valorpix/contacto --json labels"] = json.dumps({"labels": [{"name": n} for n in labels]})
        gh.responses["pr edit 632 -R Valorpix/contacto --remove-label claude-review"] = ""
        gh.responses["pr edit 632 -R Valorpix/contacto --add-label claude-review"] = ""
        return gh

    def test_relabel_removes_then_adds(self):
        gh = self.label_gh(["claude-review"])
        relabel(gh, "Valorpix/contacto", 632, LOGIN)
        self.assertEqual(writes(gh), ["pr edit 632 -R Valorpix/contacto --remove-label claude-review",
                                      "pr edit 632 -R Valorpix/contacto --add-label claude-review"])

    def test_relabel_only_adds_when_absent(self):
        gh = self.label_gh([])
        relabel(gh, "Valorpix/contacto", 632, LOGIN)
        self.assertEqual(writes(gh), ["pr edit 632 -R Valorpix/contacto --add-label claude-review"])


if __name__ == "__main__":
    unittest.main()
