import unittest
from scripts import verify_live_production_lock as live

LOCK = {
    "application_sha": "34c625c65e047fdec06a5bef7064d2de6bed48ba",
    "deployment_id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "source_branch": "fix/test-production-release",
    "pre_transaction_deployment_id": "dpl_Previous123",
    "pre_transaction_application_sha": "44c625c65e047fdec06a5bef7064d2de6bed48ba",
    "domain": "rumbo.verso.fans",
}
INSPECT = {
    "id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "target": "production",
    "readyState": "READY",
}
META = {
    "id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "target": "production",
    "readyState": "READY",
    "meta": {"githubCommitSha": "34c625c65e047fdec06a5bef7064d2de6bed48ba"},
}
BASELINE_INSPECT = {
    "id": "dpl_Previous123",
    "target": "preview",
    "readyState": "READY",
}
BASELINE_META = {
    "id": "dpl_Previous123",
    "target": None,
    "readyState": "READY",
    "meta": {"githubCommitSha": "44c625c65e047fdec06a5bef7064d2de6bed48ba"},
    "project": {"id": "prj_test"},
}
RELEASE_META = {
    "id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "target": None,
    "readyState": "READY",
    "meta": {
        "githubCommitSha": "34c625c65e047fdec06a5bef7064d2de6bed48ba",
        "githubCommitRef": "fix/test-production-release",
    },
    "project": {"id": "prj_test"},
}


class LiveProductionLockTests(unittest.TestCase):
    def test_exact_binding_passes(self):
        self.assertEqual([], live.evaluate(LOCK, INSPECT, META))

    def test_alias_deployment_drift_fails(self):
        observed = dict(INSPECT)
        observed["id"] = "dpl_other"
        self.assertTrue(any("alias deployment" in e for e in live.evaluate(LOCK, observed, META)))

    def test_metadata_deployment_drift_fails(self):
        observed = dict(META)
        observed["id"] = "dpl_other"
        self.assertTrue(any("metadata deployment" in e for e in live.evaluate(LOCK, INSPECT, observed)))

    def test_git_sha_drift_fails(self):
        observed = dict(META)
        observed["meta"] = {"githubCommitSha": "0" * 40}
        self.assertTrue(any("Git SHA" in e for e in live.evaluate(LOCK, INSPECT, observed)))

    def test_nonproduction_target_fails(self):
        observed = dict(INSPECT)
        observed["target"] = "preview"
        self.assertTrue(any("target" in e for e in live.evaluate(LOCK, observed, META)))

    def test_not_ready_fails(self):
        observed = dict(META)
        observed["readyState"] = "ERROR"
        self.assertTrue(any("ready state" in e for e in live.evaluate(LOCK, INSPECT, observed)))

    def test_pre_promotion_passes_only_on_exact_baseline_and_ready_release(self):
        self.assertEqual(
            [],
            live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, RELEASE_META),
        )

    def test_pre_promotion_stops_if_alias_has_moved(self):
        moved = dict(BASELINE_INSPECT)
        moved["id"] = "dpl_newer_release"
        errors = live.evaluate_pre_promotion(LOCK, moved, BASELINE_META, RELEASE_META)
        self.assertTrue(any("alias changed" in error for error in errors))

    def test_pre_promotion_stops_if_baseline_sha_has_changed(self):
        changed = dict(BASELINE_META)
        changed["meta"] = {"githubCommitSha": "0" * 40}
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, changed, RELEASE_META)
        self.assertTrue(any("baseline SHA changed" in error for error in errors))

    def test_pre_promotion_stops_if_pinned_release_sha_or_branch_is_wrong(self):
        changed = dict(RELEASE_META)
        changed["meta"] = {
            "githubCommitSha": "0" * 40,
            "githubCommitRef": "another-branch",
        }
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, changed)
        self.assertTrue(any("pinned release SHA mismatch" in error for error in errors))
        self.assertTrue(any("pinned release branch mismatch" in error for error in errors))

    def test_pre_promotion_stops_if_release_is_not_ready(self):
        changed = dict(RELEASE_META)
        changed["readyState"] = "BUILDING"
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, changed)
        self.assertTrue(any("pinned release is not READY" in error for error in errors))

    def test_rollback_ownership_passes_only_when_alias_is_exact_release(self):
        self.assertEqual([], live.evaluate_rollback(LOCK, INSPECT, META))

    def test_rollback_stops_if_newer_or_unexplained_release_owns_alias(self):
        moved = dict(INSPECT)
        moved["id"] = "dpl_newer_release"
        errors = live.evaluate_rollback(LOCK, moved, META)
        self.assertTrue(any("rollback stopped" in error for error in errors))

    def test_rollback_stops_if_release_sha_is_not_exact(self):
        changed = dict(META)
        changed["meta"] = {"githubCommitSha": "0" * 40}
        errors = live.evaluate_rollback(LOCK, INSPECT, changed)
        self.assertTrue(any("release SHA mismatch" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
