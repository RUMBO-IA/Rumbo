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

The minimal release is deliberately based on the currently served application instead of the newer main application tree. It introduces no new page, privacy notice, external demo CTA, route, product behavior, or unrelated public content. The release commit is kept on its versioned branch. The production surface watch uses a full-history checkout so it can inspect the exact application SHA.

## Promotion gate — mandatory live ownership check

Advancing `main` does not authorize a domain change by itself. After this lock is merged to protected `main`, the required protected-branch approval is recorded, and the required exact-head checks pass, the operator must run this command immediately before promotion:

```powershell
py -3 scripts/verify_live_production_lock.py --check-pre-promotion --scope rumbo-ia --team-id team_B8CYe4o9EUijnkiUnO8T0F8A
```

The command must return `PASS_PRE_PROMOTION`. It verifies all of the following together:
- the live canonical alias still points to the exact baseline deployment in the lock;
- the live baseline deployment still has the exact baseline application SHA in the lock and is READY;
- the pinned release deployment is READY and its Git SHA and branch exactly match the new lock;
- both deployments belong to the same Vercel project.

If the command returns `FAIL_CLOSED`, if the alias changed, or if any read is unavailable or ambiguous, stop. Do not promote, retry, or overwrite the alias. A new owner authorization and updated lock are required for a different baseline. The preflight result and its timestamp must be recorded in issue #72 immediately before the provider action.

Once the preflight passes, promote only the exact pinned Vercel deployment above. Do not rebuild as a substitute for exact deployment promotion. Immediately re-read the domain and run the live lock verifier in its default mode plus the public surface verifier.

## Authorized effect and readback

The only authorized public application delta is the footer X URL. No other application content, route, product behavior, external link, provider, commercial state, or social publication is authorized.

The post-promotion verification must confirm:
- Vercel's canonical alias points to the exact deployment ID
- the deployment is READY and the deployment Git SHA equals the application SHA above
- canonical domain returns HTTP 200 without redirects
- the full production-surface watcher matches the authorized source bytes for the legacy base HTML routes and same-origin stylesheets
- the home page contains the new X URL exactly once and contains no prior X destination

## Rollback and lock reconciliation

A rollback must never replace a deployment that superseded this release. Before restoring the baseline, run:

```powershell
py -3 scripts/verify_live_production_lock.py --check-rollback --scope rumbo-ia --team-id team_B8CYe4o9EUijnkiUnO8T0F8A
```

The command must return `PASS_ROLLBACK_OWNERSHIP`, proving that the live alias still points to this exact release deployment and SHA. If it fails, if another deployment owns the alias, or if provider state is unavailable, stop and escalate; do not repoint the domain. A rollback event in issue #72 voids any pending promotion retry.

If rollback ownership passes and the public readback requires restoration:
1. restore the exact pre-transaction deployment and baseline source recorded in the lock fields above;
2. verify the canonical domain is again serving that baseline;
3. post a rollback event to issue #72 with the preflight receipt, observed alias, deployment ID, timestamps, and reason;
4. open a normal protected-main PR restoring the complete pre-transaction lock snapshot, including its baseline application SHA, deployment ID and owner-authorization reference;
5. merge only after the standard required checks and protected-branch approval;
6. rerun the live production-lock verifier and public production-surface verifier.

Immediately after alias rollback and until lock reconciliation merges, the live-lock verifier is expected to report `FAIL_CLOSED`. This is an explicit recovery state, not a reason to bypass verification. Rollback is not reconciled until both the live alias and the production lock match the same pre-transaction authority snapshot.

## Current status

- Owner exact authorization for minimal artifact: PASS
- Minimal source commit and single-file diff: PASS
- Pre-transaction baseline pinned in lock: PASS
- Exact Vercel release deployment state: READY
- Live pre-promotion ownership check: MUST RUN IMMEDIATELY BEFORE ACTION
- Production lock updated in PR #410: PENDING
- Protected-main approval gate: PENDING
- Production alias promotion: PENDING
- Full post-promotion public readback: PENDING

## Explicit exclusions

No DNS mutation, Upload-Post/OAuth reconnection, social post publication or deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, ruleset weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SHA + LOCKED_DEPLOYMENT + LIVE_BASELINE_READBACK = PRODUCTION_TRANSACTION`
