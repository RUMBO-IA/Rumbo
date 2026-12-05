# RUMBO IA Production Authority V26

Observed: 2026-12-04
Status: OWNER_AUTHORIZED_MINIMAL_X_FOOTER_RELEASE_PENDING_PROMOTION

## Authority decision

Canonical registry issue #72 controls production promotion. The current owner authorization is [#72 comment 7426897032](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7426897032). It supersedes the broader artifact pointer recorded by the earlier migration authorization.

## Exact source and deployment

- Source branch: `fix/x-profile-link-minimal-20261204`
- Application source SHA: `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- Source parent: the exact application revision serving production when the minimal release branch was created; this is the first parent of the pinned release commit in Git ancestry
- Source delta: one file (`index.html`) and one footer URL replacement only
- New X footer destination: `https://x.com/RumboIAx`
- Vercel project: `rumbo-ia-publica`
- Deployment: `dpl_7funDDyLazekW8TZS6ppMMfqSJxd`
- Deployment readback: `READY`, exact branch and exact SHA match
- Canonical domain: `rumbo.verso.fans`
- Pre-transaction deployment and application SHA: the exact live baseline captured in `production_lock_v1.json` fields `pre_transaction_deployment_id` and `pre_transaction_application_sha`
- Protected lock state: `PROMOTION_PREPARED`

The minimal release is deliberately based on the currently served application instead of the newer main application tree. It introduces no new page, privacy notice, external demo CTA, route, product behavior, or unrelated public content. The release commit is kept on its versioned branch. The production surface watch uses a full-history checkout so it can inspect the exact application SHA.

## Promotion gate — live ownership and single-writer reservation

Advancing `main` does not authorize a domain change by itself. Promotion requires the protected lock merged to `main`, all exact-head checks passing, and the protected-branch approval gate satisfied.

Before starting, the authorized release operator must verify that no other Vercel session or API client is actively changing the canonical alias. Use one controlled owner session on the RUMBO workstation. If any out-of-band alias writer is active or suspected, stop.

Run **only** the guarded transaction runner from the repository root, in that same controlled session:

```powershell
py -3 scripts/production_alias_transaction.py --scope rumbo-ia --team-id team_B8CYe4o9EUijnkiUnO8T0F8A
```

The runner owns the complete transaction. It obtains a non-blocking OS file lock, verifies that the latest canonical issue #72 marker is the exact `PROMOTION_PREPARED` reservation for the pinned release and baseline, changes the marker to `PROMOTION_EXECUTING`, and then runs the pre-promotion live verifier with the required Vercel scope and team ID. Only a `PASS_PRE_PROMOTION` result permits it to request promotion of the exact pinned deployment. While retaining the same OS lock, it performs the post-promotion live-lock readback (again passing scope and team ID), runs the public-surface verifier, and records either `PROMOTION_COMPLETED` or an explicit abort/unverified state in issue #72.

Do **not** manually post the `PROMOTION_EXECUTING` marker, run a standalone preflight as authorization to promote, or call the Vercel promotion API separately. Do not rebuild or substitute another deployment. The runner is the only approved operator path because it binds the reservation, preflight, provider request, and post-readback in one process-held transaction.

If the runner returns `FAIL_CLOSED`, any read is unavailable or ambiguous, the live alias differs from the locked baseline, or the transaction is interrupted, stop. Do not retry the same reservation or issue another promotion request. The runner records an abort/uncertain result; a fresh owner decision and a new protected reservation are required before another attempt.

**Provider limitation:** Vercel's documented alias-assignment API replaces the previous mapping and does not expose an expected-current-deployment/compare-and-swap precondition. The OS lock serializes compliant runner processes on this workstation only. It is not a provider-enforced lock and cannot prevent an out-of-band Vercel UI/API mutation from another session or machine. The one-owner/one-session rule is therefore operational, not atomic. Do not claim atomicity. If an out-of-band alias writer is active or suspected, stop rather than promoting.

## Authorized effect and readback

The only authorized public application delta is the footer X URL. No other application content, route, product behavior, external link, provider, commercial state, or social publication is authorized.

The post-promotion verification must confirm:
- Vercel's canonical alias points to the exact deployment ID
- the deployment is READY and the deployment Git SHA equals the application SHA above
- canonical domain returns HTTP 200 without redirects
- the full production-surface watcher matches the authorized source bytes for the legacy base HTML routes and same-origin stylesheets
- the home page contains the new X URL exactly once and contains no prior X destination

## Rollback — revoke first, restore second

A rollback event must invalidate pending promotion attempts before the Vercel alias is restored. Use this order:

1. Post a rollback-started event to canonical issue #72 containing the current alias, release deployment ID/SHA, baseline deployment ID/SHA, time, and reason. Include the exact marker:
   `RUMBO_RELEASE_TRANSACTION_STATE=PROMOTION_ROLLBACK_STARTED`
   together with the five release/baseline identity fields used by the verifier. This newest issue marker immediately makes `--check-pre-promotion` fail closed and voids queued retries.
2. Open a normal protected-main PR changing `production_lock_v1.json` to `transaction_state=PROMOTION_ROLLBACK_STARTED`. Merge only after the standard required checks and protected-main approval pass. This prevents the rollback verifier from running against a stale prepared lock.
3. Run:
   ```powershell
   py -3 scripts/verify_live_production_lock.py --check-rollback --scope rumbo-ia --team-id team_B8CYe4o9EUijnkiUnO8T0F8A
   ```
   It must return `PASS_ROLLBACK_OWNERSHIP`, proving the canonical alias still points to this exact release ID/SHA and the newest issue marker says rollback has started. If another or unexplained deployment owns the alias, stop and escalate; do not repoint the domain.
4. Restore the exact baseline deployment recorded in the lock and verify the canonical domain is again serving that baseline.
5. Open a separate protected-main reconciliation PR. Set `production_lock_v1.json` to the restored baseline authority: application SHA `6eeadb84b1dd57f17c4a46891770d2425e83c742`, deployment `dpl_961FH2Y7gDi6T2unCTvii6AASvnb`, source branch `fix/public-lineage-regression-v50-clean-20261005`, the matching baseline owner-authorization receipt, and `transaction_state=RECONCILED`. In this reconciled state the release-only `pre_transaction_*` fields are omitted; they must not be populated with a fabricated second baseline. In the **same PR** restore the README production binding (application SHA, deployment ID, and owner-authorization reference) to that same baseline snapshot.
6. Publish a `RECONCILED` marker in issue #72 binding the restored deployment/SHA/branch/receipt, merge only after the standard required checks and protected-main approval pass, then rerun the live production-lock verifier and public production-surface verifier.

Immediately after alias rollback and until lock/README reconciliation merges, the live-lock verifier is expected to report `FAIL_CLOSED`. This is an explicit recovery state, not a reason to bypass verification. Rollback is not reconciled until the live alias, reconciled lock, README production binding, and issue-state marker all match the same restored authority snapshot. A `RECONCILED` lock is non-promotable: both prepared-promotion and rollback checks reject it.

## Current status

- Owner exact authorization for minimal artifact: PASS
- Minimal source commit and single-file diff: PASS
- Pre-transaction baseline pinned in lock: PASS
- Exact Vercel release deployment state: READY
- Current issue marker: `PROMOTION_PREPARED`; guarded transaction has not started
- Protected-main approval gate: PENDING
- Production alias promotion: PENDING
- Full post-promotion public readback: PENDING

## Explicit exclusions

No DNS mutation, Upload-Post/OAuth reconnection, social post publication or deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, ruleset weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SHA + LOCKED_DEPLOYMENT + LIVE_BASELINE_READBACK + EXECUTION_RESERVATION = PRODUCTION_TRANSACTION`
