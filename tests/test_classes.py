import unittest

from tests.helpers import make_facts
from pilot.classes import decision_reasons
from pilot.config import Config

CFG = Config()


class DecisionClassTests(unittest.TestCase):
    def test_plain_ui_change_is_not_decision(self):
        self.assertEqual(decision_reasons(make_facts(), CFG), [])

    def test_own_pr(self):
        self.assertIn("your own PR", decision_reasons(make_facts(author="StefanB-Qadna"), CFG))

    def test_fork(self):
        self.assertIn("from a fork or a non-member", decision_reasons(make_facts(is_fork=True), CFG))

    def test_non_member(self):
        self.assertIn("from a fork or a non-member", decision_reasons(make_facts(author_association="CONTRIBUTOR"), CFG))

    def test_large(self):
        self.assertIn("large: 1000 lines", decision_reasons(make_facts(additions=600, deletions=400), CFG))

    def test_just_under_size_limit(self):
        self.assertEqual(decision_reasons(make_facts(additions=600, deletions=399), CFG), [])

    def test_migration(self):
        self.assertIn("database", decision_reasons(make_facts(files=["supabase/migrations/2026_x.sql"]), CFG))

    def test_rls_path(self):
        self.assertIn("database", decision_reasons(make_facts(files=["db/RLS_policies.ts"]), CFG))

    def test_auth(self):
        self.assertIn("auth, payments or secrets", decision_reasons(make_facts(files=["mobile/src/auth/session.ts"]), CFG))

    def test_payments(self):
        self.assertIn("auth, payments or secrets", decision_reasons(make_facts(files=["src/billing/Paywall.tsx"]), CFG))

    def test_env_file(self):
        self.assertIn("auth, payments or secrets", decision_reasons(make_facts(files=["mobile/.env.production"]), CFG))

    def test_ci_config(self):
        self.assertIn("build, CI or release config", decision_reasons(make_facts(files=[".github/workflows/ci.yml"]), CFG))

    def test_package_json(self):
        self.assertIn("build, CI or release config", decision_reasons(make_facts(files=["mobile/package.json"]), CFG))

    def test_release_title(self):
        self.assertIn("build, CI or release config", decision_reasons(make_facts(title="Release 1.5.61"), CFG))

    def test_deploy_config(self):
        for path in ["docker-compose.staging.yml", "pluriva-api/deploy/app.yaml", "backend/Makefile", "supabase/config.toml"]:
            self.assertIn("build, CI or release config", decision_reasons(make_facts(files=[path]), CFG), path)

    def test_lockfiles(self):
        for path in ["mobile/bun.lock", "yarn.lock", "pnpm-lock.yaml"]:
            self.assertIn("build, CI or release config", decision_reasons(make_facts(files=[path]), CFG), path)

    def test_prisma_schema(self):
        self.assertIn("database", decision_reasons(make_facts(files=["platform/prisma/schema.prisma"]), CFG))

    def test_reasons_not_duplicated(self):
        reasons = decision_reasons(make_facts(files=["a/migrations/1.sql", "b/x.sql"]), CFG)
        self.assertEqual(reasons.count("database"), 1)


if __name__ == "__main__":
    unittest.main()
