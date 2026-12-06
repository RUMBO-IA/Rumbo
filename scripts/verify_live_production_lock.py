from __future__ import annotations

import argparse
import datetime as dt
import json
import pathlib
import shutil
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_LOCK = ROOT / "docs" / "brand" / "production_lock_v1.json"
TRANSACTION_ISSUE_REPO = "RUMBO-IA/Rumbo"
TRANSACTION_ISSUE_NUMBER = 72


def _deployment_sha(metadata: dict) -> str | None:
    return (metadata.get("meta") or {}).get("githubCommitSha")


def _deployment_ref(metadata: dict) -> str | None:
    return (metadata.get("meta") or {}).get("githubCommitRef")


def evaluate(lock: dict, inspect_data: dict, metadata: dict) -> list[str]:
    """Verify the live canonical alias against the post-promotion lock."""
    errors: list[str] = []
    expected_deployment = lock.get("deployment_id")
    expected_sha = lock.get("application_sha")
    if inspect_data.get("id") != expected_deployment:
        errors.append(f"alias deployment drift: expected {expected_deployment}, got {inspect_data.get('id')}")
    if metadata.get("id") != expected_deployment:
        errors.append(f"metadata deployment drift: expected {expected_deployment}, got {metadata.get('id')}")
    if inspect_data.get("target") != "production" or metadata.get("target") != "production":
        errors.append("production target mismatch")
    if inspect_data.get("readyState") != "READY" or metadata.get("readyState") != "READY":
        errors.append("production ready state mismatch")
    observed_sha = _deployment_sha(metadata)
    if observed_sha != expected_sha:
        errors.append(f"Git SHA drift: expected {expected_sha}, got {observed_sha}")
    return errors


def parse_transaction_marker(comments: list[dict]) -> dict | None:
    """Return the newest explicit release-state marker from canonical issue #72."""
    marked: list[tuple[str, int, dict]] = []
    for comment in comments:
        body = comment.get("body") or ""
        fields: dict[str, str] = {}
        for line in body.splitlines():
            line = line.strip()
            if line.startswith(("RUMBO_RELEASE_TRANSACTION_STATE=", "RUMBO_RELEASE_DEPLOYMENT_ID=",
                                "RUMBO_RELEASE_APPLICATION_SHA=", "RUMBO_RELEASE_BRANCH=",
                                "RUMBO_BASELINE_DEPLOYMENT_ID=", "RUMBO_BASELINE_APPLICATION_SHA=")):
                key, value = line.split("=", 1)
                fields[key] = value.strip()
        if fields.get("RUMBO_RELEASE_TRANSACTION_STATE"):
            marked.append((str(comment.get("created_at") or ""), int(comment.get("id") or 0), fields))
    if not marked:
        return None
    return max(marked, key=lambda row: (row[0], row[1]))[2]


def fetch_latest_transaction_marker() -> dict:
    proc = subprocess.run(
        ["gh", "api", "--paginate", "--slurp", f"repos/{TRANSACTION_ISSUE_REPO}/issues/{TRANSACTION_ISSUE_NUMBER}/comments?per_page=100"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        detail = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else f"exit {proc.returncode}"
        raise RuntimeError(f"canonical transaction issue read failed: {detail}")
    try:
        pages = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("canonical transaction issue returned invalid JSON") from exc
    if not isinstance(pages, list) or any(not isinstance(page, list) for page in pages):
        raise RuntimeError("canonical transaction issue pagination shape invalid")
    comments = [comment for page in pages for comment in page]
    marker = parse_transaction_marker(comments)
    if marker is None:
        raise RuntimeError("canonical transaction issue has no release-state marker")
    return marker


def _marker_errors(lock: dict, marker: dict | None, expected_state: str) -> list[str]:
    errors: list[str] = []
    if marker is None:
        return ["canonical issue transaction marker missing"]
    if marker.get("RUMBO_RELEASE_TRANSACTION_STATE") != expected_state:
        errors.append(
            "canonical issue transaction state mismatch: "
            f"expected {expected_state}, got {marker.get('RUMBO_RELEASE_TRANSACTION_STATE')}"
        )
    expected_fields = {
        "RUMBO_RELEASE_DEPLOYMENT_ID": lock.get("deployment_id"),
        "RUMBO_RELEASE_APPLICATION_SHA": lock.get("application_sha"),
        "RUMBO_RELEASE_BRANCH": lock.get("source_branch"),
        "RUMBO_BASELINE_DEPLOYMENT_ID": lock.get("pre_transaction_deployment_id"),
        "RUMBO_BASELINE_APPLICATION_SHA": lock.get("pre_transaction_application_sha"),
    }
    for key, expected in expected_fields.items():
        if marker.get(key) != expected:
            errors.append(f"canonical issue marker {key} mismatch")
    return errors


def evaluate_pre_promotion(
    lock: dict,
    inspect_data: dict,
    baseline_metadata: dict,
    release_metadata: dict,
    transaction_marker: dict | None = None,
) -> list[str]:
    """Allow promotion only while the live alias and canonical issue still authorize this exact baseline."""
    errors: list[str] = []
    if lock.get("transaction_state") != "PROMOTION_PREPARED":
        errors.append("pre-promotion stopped: protected lock is not in PROMOTION_PREPARED state")
    errors.extend(_marker_errors(lock, transaction_marker, "PROMOTION_EXECUTING"))

    baseline_id = lock.get("pre_transaction_deployment_id")
    baseline_sha = lock.get("pre_transaction_application_sha")
    release_id = lock.get("deployment_id")
    release_sha = lock.get("application_sha")
    release_branch = lock.get("source_branch")

    if not baseline_id or not baseline_sha or not release_branch:
        errors.append("pre-promotion lock is missing baseline or release provenance")
        return errors

    if inspect_data.get("id") != baseline_id:
        errors.append(
            f"pre-promotion alias changed: expected baseline {baseline_id}, got {inspect_data.get('id')}"
        )
    if baseline_metadata.get("id") != baseline_id:
        errors.append(
            f"pre-promotion metadata changed: expected baseline {baseline_id}, got {baseline_metadata.get('id')}"
        )
    if inspect_data.get("readyState") != "READY" or baseline_metadata.get("readyState") != "READY":
        errors.append("pre-promotion baseline is not READY")
    observed_baseline_sha = _deployment_sha(baseline_metadata)
    if observed_baseline_sha != baseline_sha:
        errors.append(
            f"pre-promotion baseline SHA changed: expected {baseline_sha}, got {observed_baseline_sha}"
        )

    if release_metadata.get("id") != release_id:
        errors.append(
            f"pinned release metadata mismatch: expected {release_id}, got {release_metadata.get('id')}"
        )
    if release_metadata.get("readyState") != "READY":
        errors.append("pinned release is not READY")
    if _deployment_sha(release_metadata) != release_sha:
        errors.append(
            f"pinned release SHA mismatch: expected {release_sha}, got {_deployment_sha(release_metadata)}"
        )
    if _deployment_ref(release_metadata) != release_branch:
        errors.append(
            f"pinned release branch mismatch: expected {release_branch}, got {_deployment_ref(release_metadata)}"
        )
    baseline_project = (baseline_metadata.get("project") or {}).get("id")
    release_project = (release_metadata.get("project") or {}).get("id")
    if not baseline_project or release_project != baseline_project:
        errors.append("pinned release project does not match the live baseline project")
    if release_id == baseline_id:
        errors.append("release deployment must differ from the pre-transaction baseline")
    return errors


def evaluate_rollback(
    lock: dict,
    inspect_data: dict,
    live_metadata: dict,
    transaction_marker: dict | None = None,
) -> list[str]:
    """Permit rollback only after a rollback-started state and while this exact release still owns the alias."""
    errors: list[str] = []
    if lock.get("transaction_state") != "PROMOTION_ROLLBACK_STARTED":
        errors.append("rollback stopped: protected lock is not in PROMOTION_ROLLBACK_STARTED state")
    errors.extend(_marker_errors(lock, transaction_marker, "PROMOTION_ROLLBACK_STARTED"))

    expected_release = lock.get("deployment_id")
    expected_sha = lock.get("application_sha")
    if inspect_data.get("id") != expected_release:
        errors.append(
            f"rollback stopped: alias is not owned by this release; expected {expected_release}, got {inspect_data.get('id')}"
        )
    if live_metadata.get("id") != expected_release:
        errors.append(
            f"rollback stopped: live metadata is not this release; expected {expected_release}, got {live_metadata.get('id')}"
        )
    if inspect_data.get("readyState") != "READY" or live_metadata.get("readyState") != "READY":
        errors.append("rollback stopped: current release is not READY")
    if _deployment_sha(live_metadata) != expected_sha:
        errors.append(
            f"rollback stopped: current release SHA mismatch; expected {expected_sha}, got {_deployment_sha(live_metadata)}"
        )
    return errors


def _run_json(argv: list[str]) -> dict:
    proc = subprocess.run(argv, cwd=ROOT, text=True, capture_output=True, encoding="utf-8", errors="replace")
    if proc.returncode != 0:
        detail = proc.stderr.strip().splitlines()[-1] if proc.stderr.strip() else f"exit {proc.returncode}"
        raise RuntimeError(f"command failed: {detail}")
    try:
        return json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("command did not return valid JSON") from exc


def _vercel_binary(vercel_bin: str | None = None) -> str:
    binary = vercel_bin or shutil.which("vercel.cmd") or shutil.which("vercel")
    if not binary:
        raise RuntimeError("Vercel CLI not found")
    return binary


def fetch_deployment_metadata(
    deployment_id: str,
    team_id: str,
    scope: str,
    vercel_bin: str | None = None,
) -> dict:
    binary = _vercel_binary(vercel_bin)
    endpoint = f"/v13/deployments/{deployment_id}?teamId={team_id}"
    return _run_json([
        binary, "api", endpoint, "--raw", "--scope", scope, "--no-color", "--non-interactive"
    ])


def observe(lock: dict, scope: str, team_id: str, vercel_bin: str | None = None) -> tuple[dict, dict]:
    binary = _vercel_binary(vercel_bin)
    domain = str(lock["domain"])
    inspect_data = _run_json([
        binary, "inspect", domain, "--json", "--scope", scope, "--no-color", "--non-interactive"
    ])
    deployment_id = str(inspect_data.get("id") or "")
    if not deployment_id:
        raise RuntimeError("Vercel inspect returned no deployment id")
    metadata = fetch_deployment_metadata(deployment_id, team_id, scope, binary)
    return inspect_data, metadata


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Verify canonical RUMBO Vercel live lock, pre-promotion baseline, or rollback ownership."
    )
    parser.add_argument("--lock", default=str(DEFAULT_LOCK))
    parser.add_argument("--scope", required=True)
    parser.add_argument("--team-id", required=True)
    parser.add_argument("--vercel-bin")
    checks = parser.add_mutually_exclusive_group()
    checks.add_argument(
        "--check-pre-promotion",
        action="store_true",
        help="Require the canonical domain to still serve the recorded baseline before promoting the pinned release.",
    )
    checks.add_argument(
        "--check-rollback",
        action="store_true",
        help="Require the canonical domain to still serve this exact release before restoring the baseline.",
    )
    args = parser.parse_args()

    lock_path = pathlib.Path(args.lock)
    lock = json.loads(lock_path.read_text(encoding="utf-8-sig"))
    inspect_data, live_metadata = observe(lock, args.scope, args.team_id, args.vercel_bin)

    if args.check_pre_promotion:
        release_metadata = fetch_deployment_metadata(
            str(lock["deployment_id"]), args.team_id, args.scope, args.vercel_bin
        )
        marker = fetch_latest_transaction_marker()
        errors = evaluate_pre_promotion(lock, inspect_data, live_metadata, release_metadata, marker)
        status = "PASS_PRE_PROMOTION" if not errors else "FAIL_CLOSED"
        expected = {
            "baseline_deployment_id": lock.get("pre_transaction_deployment_id"),
            "baseline_application_sha": lock.get("pre_transaction_application_sha"),
            "release_deployment_id": lock.get("deployment_id"),
            "release_application_sha": lock.get("application_sha"),
            "release_branch": lock.get("source_branch"),
        }
    elif args.check_rollback:
        marker = fetch_latest_transaction_marker()
        errors = evaluate_rollback(lock, inspect_data, live_metadata, marker)
        status = "PASS_ROLLBACK_OWNERSHIP" if not errors else "FAIL_CLOSED"
        expected = {
            "release_deployment_id": lock.get("deployment_id"),
            "release_application_sha": lock.get("application_sha"),
            "rollback_to_deployment_id": lock.get("pre_transaction_deployment_id"),
        }
    else:
        errors = evaluate(lock, inspect_data, live_metadata)
        if lock.get("transaction_state") == "PROMOTION_COMPLETED":
            try:
                marker = fetch_latest_transaction_marker()
                errors.extend(_marker_errors(lock, marker, "PROMOTION_COMPLETED"))
            except Exception as exc:
                errors.append(f"completed transaction marker read failed: {exc}")
        status = "PASS" if not errors else "FAIL_CLOSED"
        expected = {
            "deployment_id": lock.get("deployment_id"),
            "application_sha": lock.get("application_sha"),
        }

    result = {
        "schema": "rumbo.brand.live-production-lock-verification/v2",
        "observed_at": dt.datetime.now(dt.timezone.utc).isoformat(),
        "domain": lock.get("domain"),
        "mode": (
            "PRE_PROMOTION" if args.check_pre_promotion
            else "ROLLBACK_OWNERSHIP" if args.check_rollback
            else "LIVE_LOCK"
        ),
        "expected": expected,
        "observed": {
            "deployment_id": inspect_data.get("id"),
            "application_sha": _deployment_sha(live_metadata),
            "target": live_metadata.get("target"),
            "ready_state": live_metadata.get("readyState"),
        },
        "errors": errors,
        "status": status,
    }
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
