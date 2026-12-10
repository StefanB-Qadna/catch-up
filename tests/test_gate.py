import unittest

from tests.helpers import make_facts
from pilot.gate import merge_blockers, merge_method


def blockers(follow_up=False, ci_bugs=0, reviewed_head="abc123", ci_comment_id=900, **overrides):
    return merge_blockers(make_facts(**overrides), reviewed_head, ci_bugs, follow_up, ci_comment_id)


class GateTests(unittest.TestCase):
    def test_all_green_merges(self):
        self.assertEqual(blockers(), [])

    def test_head_moved_blocks(self):
        self.assertIn("head moved since review", blockers(reviewed_head="old"))

    def test_base_not_default_blocks(self):
        self.assertIn("base is feature-x, not main", blockers(base="feature-x"))

    def test_conflicts_block(self):
        self.assertIn("conflicts", blockers(mergeable="CONFLICTING"))

    def test_unknown_mergeable_blocks(self):
        self.assertIn("mergeability unknown", blockers(mergeable="UNKNOWN"))

    def test_no_checks_blocks(self):
        self.assertIn("no CI checks", blockers(checks=[]))

    def test_pending_check_blocks(self):
        checks = [{"name": "test", "status": "IN_PROGRESS", "conclusion": ""}]
        self.assertIn("CI not green: test", blockers(checks=checks))

    def test_failed_check_blocks(self):
        checks = [{"name": "a", "status": "COMPLETED", "conclusion": "SUCCESS"},
                  {"name": "e2e", "status": "COMPLETED", "conclusion": "FAILURE"}]
        self.assertIn("CI not green: e2e", blockers(checks=checks))

    def test_skipped_and_neutral_pass(self):
        checks = [{"name": "a", "status": "COMPLETED", "conclusion": "SKIPPED"},
                  {"name": "b", "status": "COMPLETED", "conclusion": "NEUTRAL"}]
        self.assertEqual(blockers(checks=checks), [])

    def test_ci_review_missing_blocks(self):
        self.assertIn("CI review missing", blockers(ci_review="missing"))

    def test_ci_review_pending_blocks(self):
        self.assertIn("CI review pending", blockers(ci_review="pending"))

    def test_follow_up_skips_ci_review(self):
        self.assertEqual(blockers(follow_up=True, ci_review="missing"), [])

    def test_ci_bugs_block(self):
        self.assertIn("CI review found 2 bugs", blockers(ci_bugs=2))

    def test_ci_comment_not_read_blocks(self):
        self.assertIn("CI review comment not checked by the reviewer", blockers(ci_comment_id=None))

    def test_stale_ci_comment_blocks(self):
        self.assertIn("CI review comment not checked by the reviewer", blockers(ci_comment_id=800))

    def test_untrusted_author_skips_ci_review(self):
        self.assertEqual(blockers(author_association="CONTRIBUTOR", ci_review="missing", ci_comment_id=None), [])

    def test_fork_skips_ci_review(self):
        self.assertEqual(blockers(is_fork=True, ci_review="missing", ci_comment_id=None), [])

    def test_behind_blocks(self):
        self.assertIn("branch is behind its base", blockers(merge_state="BEHIND"))

    def test_dirty_blocks(self):
        self.assertIn("conflicts", blockers(merge_state="DIRTY"))

    def test_other_reviewer_blocks(self):
        self.assertIn("changes requested by henrikgruber", blockers(other_blocking_reviewers=["henrikgruber"]))


class MergeMethodTests(unittest.TestCase):
    def test_merge_method_astra(self):
        self.assertEqual(merge_method({"allow_squash_merge": True, "allow_merge_commit": False, "allow_rebase_merge": False}), "squash")

    def test_merge_method_prefers_squash(self):
        self.assertEqual(merge_method({"allow_squash_merge": True, "allow_merge_commit": True, "allow_rebase_merge": True}), "squash")

    def test_merge_method_falls_back(self):
        self.assertEqual(merge_method({"allow_squash_merge": False, "allow_merge_commit": False, "allow_rebase_merge": True}), "rebase")


if __name__ == "__main__":
    unittest.main()
