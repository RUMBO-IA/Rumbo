import unittest
from scripts import verify_live_production_lock as live

LOCK = {
    "application_sha": "34c625c65e047fdec06a5bef7064d2de6bed48ba",
    "deployment_id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "source_branch": "fix/test-production-release",
    "pre_transaction_deployment_id": "dpl_Previous123",
    "pre_transaction_application_sha": "44c625c65e047fdec06a5bef7064d2de6bed48ba",
    "transaction_state": "PROMOTION_PREPARED",
    "domain": "rumbo.verso.fans",
}
PREPARED_MARKER = {
    "RUMBO_RELEASE_TRANSACTION_STATE": "PROMOTION_PREPARED",
    "RUMBO_RELEASE_DEPLOYMENT_ID": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "RUMBO_RELEASE_APPLICATION_SHA": "34c625c65e047fdec06a5bef7064d2de6bed48ba",
    "RUMBO_RELEASE_BRANCH": "fix/test-production-release",
    "RUMBO_BASELINE_DEPLOYMENT_ID": "dpl_Previous123",
    "RUMBO_BASELINE_APPLICATION_SHA": "44c625c65e047fdec06a5bef7064d2de6bed48ba",
}
EXECUTING_MARKER = dict(PREPARED_MARKER, RUMBO_RELEASE_TRANSACTION_STATE="PROMOTION_EXECUTING")
COMPLETED_MARKER = dict(PREPARED_MARKER, RUMBO_RELEASE_TRANSACTION_STATE="PROMOTION_COMPLETED")
ABORTED_MARKER = dict(PREPARED_MARKER, RUMBO_RELEASE_TRANSACTION_STATE="PROMOTION_ABORTED")
ROLLBACK_MARKER = dict(PREPARED_MARKER, RUMBO_RELEASE_TRANSACTION_STATE="PROMOTION_ROLLBACK_STARTED")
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
    def test_latest_transaction_marker_is_selected_by_timestamp_and_id(self):
        comments = [
            {"id": 20, "created_at": "2026-12-04T23:00:00Z", "body": "RUMBO_RELEASE_TRANSACTION_STATE=PROMOTION_PREPARED" + chr(10)},
            {"id": 21, "created_at": "2026-12-04T23:30:00Z", "body": "RUMBO_RELEASE_TRANSACTION_STATE=PROMOTION_ROLLBACK_STARTED" + chr(10) + "RUMBO_RELEASE_DEPLOYMENT_ID=dpl_new"},
        ]
        marker = live.parse_transaction_marker(comments)
        self.assertEqual("PROMOTION_ROLLBACK_STARTED", marker["RUMBO_RELEASE_TRANSACTION_STATE"])
        self.assertEqual("dpl_new", marker["RUMBO_RELEASE_DEPLOYMENT_ID"])

    def test_transaction_marker_is_missing_when_no_explicit_state_exists(self):
        self.assertIsNone(live.parse_transaction_marker([{"id": 1, "body": "ordinary comment"}]))

    def test_completed_lock_requires_exact_completion_marker(self):
        completed_lock = dict(LOCK, transaction_state="PROMOTION_COMPLETED")
        self.assertEqual([], live._marker_errors(completed_lock, COMPLETED_MARKER, "PROMOTION_COMPLETED"))

    def test_completed_lock_rejects_aborted_or_mismatched_marker(self):
        completed_lock = dict(LOCK, transaction_state="PROMOTION_COMPLETED")
        errors = live._marker_errors(completed_lock, ABORTED_MARKER, "PROMOTION_COMPLETED")
        self.assertTrue(any("state mismatch" in error for error in errors))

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

    def test_pre_promotion_passes_only_on_exact_baseline_release_and_issue_marker(self):
        self.assertEqual(
            [],
            live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, RELEASE_META, EXECUTING_MARKER),
        )

    def test_pre_promotion_stops_if_alias_has_moved(self):
        moved = dict(BASELINE_INSPECT)
        moved["id"] = "dpl_newer_release"
        errors = live.evaluate_pre_promotion(LOCK, moved, BASELINE_META, RELEASE_META, EXECUTING_MARKER)
        self.assertTrue(any("alias changed" in error for error in errors))

    def test_pre_promotion_stops_if_baseline_sha_has_changed(self):
        changed = dict(BASELINE_META)
        changed["meta"] = {"githubCommitSha": "0" * 40}
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, changed, RELEASE_META, EXECUTING_MARKER)
        self.assertTrue(any("baseline SHA changed" in error for error in errors))

    def test_pre_promotion_stops_if_pinned_release_sha_or_branch_is_wrong(self):
        changed = dict(RELEASE_META)
        changed["meta"] = {
            "githubCommitSha": "0" * 40,
            "githubCommitRef": "another-branch",
        }
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, changed, EXECUTING_MARKER)
        self.assertTrue(any("pinned release SHA mismatch" in error for error in errors))
        self.assertTrue(any("pinned release branch mismatch" in error for error in errors))

    def test_pre_promotion_stops_if_release_is_not_ready(self):
        changed = dict(RELEASE_META)
        changed["readyState"] = "BUILDING"
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, changed, EXECUTING_MARKER)
        self.assertTrue(any("pinned release is not READY" in error for error in errors))

    def test_pre_promotion_stops_until_execution_reservation_is_recorded(self):
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, RELEASE_META, PREPARED_MARKER)
        self.assertTrue(any("transaction state mismatch" in error for error in errors))

    def test_pre_promotion_stops_when_rollback_marker_voids_pending_promotion(self):
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, RELEASE_META, ROLLBACK_MARKER)
        self.assertTrue(any("transaction state mismatch" in error for error in errors))

    def test_pre_promotion_stops_when_issue_marker_is_missing(self):
        errors = live.evaluate_pre_promotion(LOCK, BASELINE_INSPECT, BASELINE_META, RELEASE_META, None)
        self.assertTrue(any("transaction marker missing" in error for error in errors))

    def test_rollback_ownership_passes_only_after_protected_rollback_state_and_exact_release_ownership(self):
        rollback_lock = dict(LOCK, transaction_state="PROMOTION_ROLLBACK_STARTED")
        self.assertEqual([], live.evaluate_rollback(rollback_lock, INSPECT, META, ROLLBACK_MARKER))

    def test_rollback_stops_if_rollback_state_has_not_been_recorded(self):
        errors = live.evaluate_rollback(LOCK, INSPECT, META, PREPARED_MARKER)
        self.assertTrue(any("PROMOTION_ROLLBACK_STARTED" in error for error in errors))

    def test_rollback_stops_if_newer_or_unexplained_release_owns_alias(self):
        rollback_lock = dict(LOCK, transaction_state="PROMOTION_ROLLBACK_STARTED")
        moved = dict(INSPECT)
        moved["id"] = "dpl_newer_release"
        errors = live.evaluate_rollback(rollback_lock, moved, META, ROLLBACK_MARKER)
        self.assertTrue(any("rollback stopped" in error for error in errors))

    def test_rollback_stops_if_release_sha_is_not_exact(self):
        rollback_lock = dict(LOCK, transaction_state="PROMOTION_ROLLBACK_STARTED")
        changed = dict(META)
        changed["meta"] = {"githubCommitSha": "0" * 40}
        errors = live.evaluate_rollback(rollback_lock, INSPECT, changed, ROLLBACK_MARKER)
        self.assertTrue(any("release SHA mismatch" in error for error in errors))


if __name__ == "__main__":
    unittest.main()
