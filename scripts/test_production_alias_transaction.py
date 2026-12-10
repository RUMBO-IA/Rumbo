from __future__ import annotations

import pathlib
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from scripts.production_alias_transaction import (
    ExclusiveFileLock,
    ROOT,
    marker_body,
    validate_marker,
    _run_live_lock_verifier,
    run_transaction,
)

LOCK = {
    "deployment_id": "dpl_Target123",
    "application_sha": "a" * 40,
    "source_branch": "fix/test",
    "pre_transaction_deployment_id": "dpl_Base123",
    "pre_transaction_application_sha": "b" * 40,
}


class ProductionAliasTransactionTests(unittest.TestCase):
    def test_live_lock_verifier_always_receives_scope_and_team_id(self):
        with patch("scripts.production_alias_transaction._run_verifier", return_value={"status": "PASS"}) as verifier:
            _run_live_lock_verifier("rumbo-ia", "team_example", "--check-pre-promotion")
            _run_live_lock_verifier("rumbo-ia", "team_example")
        calls = verifier.call_args_list
        self.assertEqual(
            calls[0].args[1:],
            ("--check-pre-promotion", "--scope", "rumbo-ia", "--team-id", "team_example"),
        )
        self.assertEqual(
            calls[1].args[1:],
            ("--scope", "rumbo-ia", "--team-id", "team_example"),
        )

    def test_marker_body_contains_full_release_and_baseline_binding(self):
        body = marker_body(LOCK, "PROMOTION_EXECUTING")
        for expected in (
            "RUMBO_RELEASE_TRANSACTION_STATE=PROMOTION_EXECUTING",
            "RUMBO_RELEASE_DEPLOYMENT_ID=dpl_Target123",
            f"RUMBO_RELEASE_APPLICATION_SHA={'a' * 40}",
            "RUMBO_RELEASE_BRANCH=fix/test",
            "RUMBO_BASELINE_DEPLOYMENT_ID=dpl_Base123",
            f"RUMBO_BASELINE_APPLICATION_SHA={'b' * 40}",
        ):
            self.assertIn(expected, body)

    def test_exact_marker_passes(self):
        import scripts.production_alias_transaction as transaction
        marker = transaction.live_lock.parse_transaction_marker([
            {"id": 1, "created_at": "2026-12-05T00:00:00Z",
             "body": marker_body(LOCK, "PROMOTION_EXECUTING")}
        ])
        self.assertEqual([], validate_marker(LOCK, marker, "PROMOTION_EXECUTING"))

    def test_mismatched_state_fails(self):
        marker = {
            "RUMBO_RELEASE_TRANSACTION_STATE": "PROMOTION_PREPARED",
            "RUMBO_RELEASE_DEPLOYMENT_ID": "dpl_Target123",
            "RUMBO_RELEASE_APPLICATION_SHA": "a" * 40,
            "RUMBO_RELEASE_BRANCH": "fix/test",
            "RUMBO_BASELINE_DEPLOYMENT_ID": "dpl_Base123",
            "RUMBO_BASELINE_APPLICATION_SHA": "b" * 40,
        }
        self.assertTrue(any("transaction state" in error for error in validate_marker(LOCK, marker, "PROMOTION_EXECUTING")))

    def test_mismatched_release_identity_fails(self):
        marker = {
            "RUMBO_RELEASE_TRANSACTION_STATE": "PROMOTION_EXECUTING",
            "RUMBO_RELEASE_DEPLOYMENT_ID": "dpl_other",
            "RUMBO_RELEASE_APPLICATION_SHA": "a" * 40,
            "RUMBO_RELEASE_BRANCH": "fix/test",
            "RUMBO_BASELINE_DEPLOYMENT_ID": "dpl_Base123",
            "RUMBO_BASELINE_APPLICATION_SHA": "b" * 40,
        }
        self.assertTrue(any("DEPLOYMENT_ID" in error for error in validate_marker(LOCK, marker, "PROMOTION_EXECUTING")))

    def test_ambiguous_provider_response_completes_only_after_exact_readback(self):
        import json
        import scripts.production_alias_transaction as transaction

        test_lock = {
            **LOCK,
            "registry_issue": "RUMBO-IA/Rumbo#72",
            "owner_authorization_comment_id": 123,
            "domain": "rumbo.verso.fans",
            "project_id": "prj_test",
            "status": "AUTHORIZED",
            "transaction_state": "PROMOTION_PREPARED",
        }
        def marker(state):
            return {
                "RUMBO_RELEASE_TRANSACTION_STATE": state,
                "RUMBO_RELEASE_DEPLOYMENT_ID": test_lock["deployment_id"],
                "RUMBO_RELEASE_APPLICATION_SHA": test_lock["application_sha"],
                "RUMBO_RELEASE_BRANCH": test_lock["source_branch"],
                "RUMBO_BASELINE_DEPLOYMENT_ID": test_lock["pre_transaction_deployment_id"],
                "RUMBO_BASELINE_APPLICATION_SHA": test_lock["pre_transaction_application_sha"],
            }

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            lock_path = root / "production_lock_v1.json"
            lock_path.write_text(json.dumps(test_lock), encoding="utf-8")
            markers = [marker("PROMOTION_PREPARED"), marker("PROMOTION_EXECUTING"), marker("PROMOTION_COMPLETED")]
            with patch.object(transaction.live_lock, "fetch_latest_transaction_marker", side_effect=markers), \
                 patch.object(transaction, "_run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                 patch.object(transaction, "_run_live_lock_verifier", side_effect=[
                     {"status": "PASS_PRE_PROMOTION"},
                     {"status": "PASS", "observed": {"deployment_id": LOCK["deployment_id"]}},
                 ]), \
                 patch.object(transaction, "_call_promote", side_effect=RuntimeError("Vercel CLI returned invalid JSON")), \
                 patch.object(transaction, "_public_verification", return_value={
                     "status": "PASS", "application_sha": LOCK["application_sha"],
                 }):
                result = run_transaction(
                    lock_path=lock_path,
                    scope="rumbo-ia",
                    team_id="team_test",
                    lock_path_for_mutex=root / "alias.lock",
                )

        self.assertEqual("PROMOTION_COMPLETED", result["status"])
        self.assertEqual("AMBIGUOUS_ERROR_RECONCILED_BY_READBACK", result["vercel_response_state"])
        self.assertIsNone(result["vercel_response"])

    def test_ambiguous_provider_response_without_readback_is_unverified_and_not_retried(self):
        import json
        import scripts.production_alias_transaction as transaction

        test_lock = {
            **LOCK,
            "registry_issue": "RUMBO-IA/Rumbo#72",
            "owner_authorization_comment_id": 123,
            "domain": "rumbo.verso.fans",
            "project_id": "prj_test",
            "status": "AUTHORIZED",
            "transaction_state": "PROMOTION_PREPARED",
        }
        def marker(state):
            return {
                "RUMBO_RELEASE_TRANSACTION_STATE": state,
                "RUMBO_RELEASE_DEPLOYMENT_ID": test_lock["deployment_id"],
                "RUMBO_RELEASE_APPLICATION_SHA": test_lock["application_sha"],
                "RUMBO_RELEASE_BRANCH": test_lock["source_branch"],
                "RUMBO_BASELINE_DEPLOYMENT_ID": test_lock["pre_transaction_deployment_id"],
                "RUMBO_BASELINE_APPLICATION_SHA": test_lock["pre_transaction_application_sha"],
            }

        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            lock_path = root / "production_lock_v1.json"
            lock_path.write_text(json.dumps(test_lock), encoding="utf-8")
            markers = [marker("PROMOTION_PREPARED"), marker("PROMOTION_EXECUTING"), marker("PROMOTION_UNVERIFIED")]
            with patch.object(transaction.live_lock, "fetch_latest_transaction_marker", side_effect=markers), \
                 patch.object(transaction, "_run", return_value=subprocess.CompletedProcess([], 0, "", "")), \
                 patch.object(transaction, "_run_live_lock_verifier", side_effect=[
                     {"status": "PASS_PRE_PROMOTION"},
                     RuntimeError("alias readback unavailable"),
                 ]), \
                 patch.object(transaction, "_call_promote", side_effect=RuntimeError("connection reset")):
                with self.assertRaisesRegex(RuntimeError, "ambiguous"):
                    run_transaction(
                        lock_path=lock_path,
                        scope="rumbo-ia",
                        team_id="team_test",
                        lock_path_for_mutex=root / "alias.lock",
                    )

    def test_file_lock_blocks_a_second_process_and_releases_cleanly(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            lock_path = pathlib.Path(temp_dir) / "production.lock"
            child_code = (
                "import pathlib,sys; "
                "from scripts.production_alias_transaction import ExclusiveFileLock; "
                "p=pathlib.Path(sys.argv[1]); "
                "cm=ExclusiveFileLock(p); "
                "cm.__enter__(); "
                "cm.__exit__(None,None,None)"
            )
            with ExclusiveFileLock(lock_path):
                blocked = subprocess.run(
                    [sys.executable, "-c", child_code, str(lock_path)],
                    cwd=ROOT, text=True, capture_output=True, check=False,
                )
                self.assertNotEqual(0, blocked.returncode)
                self.assertIn("production alias lock is already held", blocked.stderr)
            released = subprocess.run(
                [sys.executable, "-c", child_code, str(lock_path)],
                cwd=ROOT, text=True, capture_output=True, check=False,
            )
            self.assertEqual(0, released.returncode, released.stderr)


if __name__ == "__main__":
    unittest.main()
