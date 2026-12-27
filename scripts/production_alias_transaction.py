from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import pathlib
import shutil
import subprocess
import sys
import tempfile
import time
from typing import Any

from scripts import verify_live_production_lock as live_lock

ROOT = pathlib.Path(__file__).resolve().parents[1]
DEFAULT_LOCK = ROOT / "docs" / "brand" / "production_lock_v1.json"
ISSUE_REPO = "RUMBO-IA/Rumbo"
ISSUE_NUMBER = 72


def _identity_fields(lock: dict[str, Any]) -> dict[str, str]:
    return {
        "RUMBO_RELEASE_DEPLOYMENT_ID": str(lock["deployment_id"]),
        "RUMBO_RELEASE_APPLICATION_SHA": str(lock["application_sha"]),
        "RUMBO_RELEASE_BRANCH": str(lock["source_branch"]),
        "RUMBO_BASELINE_DEPLOYMENT_ID": str(lock["pre_transaction_deployment_id"]),
        "RUMBO_BASELINE_APPLICATION_SHA": str(lock["pre_transaction_application_sha"]),
    }


def marker_body(lock: dict[str, Any], state: str, detail: str = "") -> str:
    lines = [
        f"RUMBO_RELEASE_TRANSACTION_STATE={state}",
        *[f"{key}={value}" for key, value in _identity_fields(lock).items()],
    ]
    if detail:
        lines.extend(["", detail])
    return "\n".join(lines)


def validate_marker(lock: dict[str, Any], marker: dict[str, str] | None, state: str) -> list[str]:
    if marker is None:
        return ["canonical release marker is missing"]
    errors: list[str] = []
    observed_state = marker.get("RUMBO_RELEASE_TRANSACTION_STATE")
    if observed_state != state:
        errors.append(f"expected transaction state {state}, got {observed_state}")
    for key, value in _identity_fields(lock).items():
        if marker.get(key) != value:
            errors.append(f"transaction marker mismatch: {key}")
    return errors


class ExclusiveFileLock:
    """Non-blocking OS file lock. The OS releases it automatically on process exit."""

    def __init__(self, path: pathlib.Path):
        self.path = path
        self.handle = None
        self._windows = os.name == "nt"

    def __enter__(self) -> "ExclusiveFileLock":
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.handle = self.path.open("a+b", buffering=0)
        if self.path.stat().st_size == 0:
            self.handle.write(b"\0")
            self.handle.flush()
        self.handle.seek(0)
        try:
            if self._windows:
                import msvcrt
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as exc:
            self.handle.close()
            self.handle = None
            raise RuntimeError(f"production alias lock is already held: {self.path}") from exc
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self.handle is None:
            return
        try:
            self.handle.seek(0)
            if self._windows:
                import msvcrt
                msvcrt.locking(self.handle.fileno(), msvcrt.LK_UNLCK, 1)
            else:
                import fcntl
                fcntl.flock(self.handle.fileno(), fcntl.LOCK_UN)
        finally:
            self.handle.close()
            self.handle = None


def _run(argv: list[str], *, timeout: int = 120) -> subprocess.CompletedProcess[str]:
    proc = subprocess.run(
        argv,
        cwd=ROOT,
        text=True,
        capture_output=True,
        encoding="utf-8",
        errors="replace",
        timeout=timeout,
        check=False,
    )
    if proc.returncode:
        detail = (proc.stderr or proc.stdout).strip()[-4000:]
        raise RuntimeError(f"command failed ({proc.returncode}): {' '.join(argv[:4])}\n{detail}")
    return proc


def _post_issue_marker(lock: dict[str, Any], state: str, detail: str = "") -> dict[str, str]:
    body = marker_body(lock, state, detail)
    _run([
        "gh", "issue", "comment", str(ISSUE_NUMBER),
        "--repo", ISSUE_REPO, "--body", body,
    ])
    marker = live_lock.fetch_latest_transaction_marker()
    errors = validate_marker(lock, marker, state)
    if errors:
        raise RuntimeError("new canonical issue marker could not be verified: " + "; ".join(errors))
    return marker


def _vercel_binary() -> str:
    binary = shutil.which("vercel.cmd") or shutil.which("vercel")
    if not binary:
        raise RuntimeError("Vercel CLI not found on PATH")
    return binary


def _run_verifier(script: pathlib.Path, *args: str) -> dict[str, Any]:
    proc = _run([sys.executable, str(script), *args], timeout=180)
    try:
        result = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError(f"verifier returned invalid JSON: {script.name}") from exc
    if result.get("status") not in {"PASS", "PASS_PRE_PROMOTION", "PASS_ROLLBACK_OWNERSHIP"}:
        raise RuntimeError(f"{script.name} failed: {json.dumps(result, sort_keys=True)}")
    return result


def _call_promote(lock: dict[str, Any], team_id: str, scope: str) -> dict[str, Any]:
    binary = _vercel_binary()
    project_id = str(lock["project_id"])
    deployment_id = str(lock["deployment_id"])
    endpoint = f"/v10/projects/{project_id}/promote/{deployment_id}?teamId={team_id}"
    proc = _run([
        binary, "api", endpoint,
        "-X", "POST", "--raw", "--scope", scope,
        "--no-color", "--non-interactive",
    ], timeout=180)
    try:
        response = json.loads(proc.stdout)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Vercel promote API returned invalid JSON") from exc
    if response.get("success") is False:
        raise RuntimeError(f"Vercel rejected promotion: {json.dumps(response, sort_keys=True)}")
    return response


def _run_live_lock_verifier(scope: str, team_id: str, *args: str) -> dict[str, Any]:
    return _run_verifier(
        ROOT / "scripts" / "verify_live_production_lock.py",
        *args, "--scope", scope, "--team-id", team_id,
    )


def _public_verification(lock: dict[str, Any]) -> dict[str, Any]:
    result = _run_verifier(ROOT / "scripts" / "verify_public_production_surface.py")
    if result.get("application_sha") != lock.get("application_sha"):
        raise RuntimeError("public-surface verifier used a different application SHA")
    return result


def run_transaction(
    *,
    lock_path: pathlib.Path,
    scope: str,
    team_id: str,
    lock_path_for_mutex: pathlib.Path,
    timeout_seconds: int = 90,
) -> dict[str, Any]:
    lock = json.loads(lock_path.read_text(encoding="utf-8-sig"))
    required = (
        "deployment_id", "application_sha", "source_branch",
        "pre_transaction_deployment_id", "pre_transaction_application_sha",
        "domain", "project_id",
    )
    missing = [key for key in required if not lock.get(key)]
    if missing:
        raise RuntimeError("production lock missing fields: " + ", ".join(missing))
    if lock.get("status") != "AUTHORIZED" or lock.get("transaction_state") != "PROMOTION_PREPARED":
        raise RuntimeError("protected production lock is not AUTHORIZED / PROMOTION_PREPARED")

    with ExclusiveFileLock(lock_path_for_mutex):
        prepared = live_lock.fetch_latest_transaction_marker()
        errors = validate_marker(lock, prepared, "PROMOTION_PREPARED")
        if errors:
            raise RuntimeError("promotion refused before consuming the one-use marker: " + "; ".join(errors))

        # The reservation is one-use. From this point onward, every failure is recorded
        # as an abort/uncertain outcome; this runner must never retry the provider write.
        executing_detail = (
            f"Runner host: {os.environ.get('COMPUTERNAME', 'unknown')}\n"
            f"Runner PID: {os.getpid()}\n"
            f"Lock file: {lock_path_for_mutex}\n"
            "The exclusive OS lock is held continuously through preflight, the Vercel "
            "promotion request, and post-promotion verification. No separate alias writer "
            "may operate during this transaction."
        )
        _post_issue_marker(lock, "PROMOTION_EXECUTING", executing_detail)

        try:
            preflight = _run_live_lock_verifier(scope, team_id, "--check-pre-promotion")
        except Exception as exc:
            _post_issue_marker(lock, "PROMOTION_ABORTED", f"Preflight failed; no Vercel write was issued.\nReason: {exc}")
            raise

        try:
            promote_response = _call_promote(lock, team_id, scope)
        except Exception as exc:
            # A provider/client error does not prove that the remote write had no effect.
            # Re-read the exact live alias and full authorized surface before adjudicating.
            try:
                live_result = _run_live_lock_verifier(scope, team_id)
                surface_result = _public_verification(lock)
            except Exception as verify_exc:
                _post_issue_marker(
                    lock, "PROMOTION_UNVERIFIED",
                    "The Vercel promotion request returned an error or ambiguous response. "
                    "The provider write outcome is unknown because post-request readback did not "
                    "verify the exact release. No second provider request was issued.\n"
                    f"Request error: {exc}\nReadback error: {verify_exc}",
                )
                raise RuntimeError(
                    "promotion request outcome is ambiguous and could not be reconciled: "
                    f"{verify_exc}"
                ) from exc

            completed_detail = (
                "The Vercel promotion command returned an error or ambiguous response; no success "
                "was inferred from that response. A post-request provider inspection and public-content check verified the "
                "exact pinned production deployment and complete authorized public surface.\n"
                f"Observed at: {dt.datetime.now(dt.timezone.utc).isoformat()}\n"
                f"Preflight: {json.dumps(preflight, sort_keys=True)}\n"
                f"Live lock: {json.dumps(live_result, sort_keys=True)}\n"
                f"Public surface: {json.dumps(surface_result, sort_keys=True)}\n"
                f"Provider/client error: {exc}"
            )
            _post_issue_marker(lock, "PROMOTION_COMPLETED", completed_detail)
            return {
                "status": "PROMOTION_COMPLETED",
                "domain": lock["domain"],
                "deployment_id": lock["deployment_id"],
                "application_sha": lock["application_sha"],
                "preflight": preflight,
                "vercel_response": None,
                "vercel_response_state": "AMBIGUOUS_ERROR_RECONCILED_BY_READBACK",
                "live_lock": live_result,
                "public_surface": surface_result,
            }

        deadline = time.monotonic() + timeout_seconds
        last_error = "post-promotion verification did not run"
        live_result: dict[str, Any] | None = None
        surface_result: dict[str, Any] | None = None
        while time.monotonic() < deadline:
            try:
                live_result = _run_live_lock_verifier(scope, team_id)
                surface_result = _public_verification(lock)
                break
            except Exception as exc:
                last_error = str(exc)
                time.sleep(3)

        if live_result is None or surface_result is None:
            _post_issue_marker(
                lock, "PROMOTION_UNVERIFIED",
                "Vercel accepted the promotion request, but post-promotion verification did not establish the exact public state. "
                "No second promotion request was issued. Manual reconciliation is required.\n"
                f"Last verification error: {last_error}",
            )
            raise RuntimeError(f"promotion submitted but final verification is not proven: {last_error}")

        completed_detail = (
            "Vercel accepted the native promotion request; the protected live-lock verifier and public-surface verifier both passed.\n"
            f"Observed at: {dt.datetime.now(dt.timezone.utc).isoformat()}\n"
            f"Preflight: {json.dumps(preflight, sort_keys=True)}\n"
            f"Live lock: {json.dumps(live_result, sort_keys=True)}\n"
            f"Public surface: {json.dumps(surface_result, sort_keys=True)}\n"
            f"Vercel response: {json.dumps(promote_response, sort_keys=True)}"
        )
        _post_issue_marker(lock, "PROMOTION_COMPLETED", completed_detail)
        return {
            "status": "PROMOTION_COMPLETED",
            "domain": lock["domain"],
            "deployment_id": lock["deployment_id"],
            "application_sha": lock["application_sha"],
            "preflight": preflight,
            "vercel_response": promote_response,
            "live_lock": live_result,
            "public_surface": surface_result,
        }


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run the RUMBO production alias transaction under one OS-held exclusive lock."
    )
    parser.add_argument("--lock", type=pathlib.Path, default=DEFAULT_LOCK)
    parser.add_argument("--scope", required=True)
    parser.add_argument("--team-id", required=True)
    parser.add_argument("--timeout-seconds", type=int, default=90)
    parser.add_argument(
        "--mutex-path",
        type=pathlib.Path,
        help="Override lock path for tests; production defaults to a per-user LocalAppData lock file.",
    )
    args = parser.parse_args()
    local_root = pathlib.Path(os.environ.get("LOCALAPPDATA") or pathlib.Path.home())
    mutex_path = args.mutex_path or local_root / "RUMBO" / "locks" / "vercel-production-alias.lock"
    try:
        result = run_transaction(
            lock_path=args.lock,
            scope=args.scope,
            team_id=args.team_id,
            lock_path_for_mutex=mutex_path,
            timeout_seconds=args.timeout_seconds,
        )
        print(json.dumps(result, indent=2, sort_keys=True))
        return 0
    except Exception as exc:
        print(json.dumps({"status": "FAIL_CLOSED", "error": str(exc)}, indent=2, sort_keys=True))
        return 1


if __name__ == "__main__":
    sys.exit(main())
