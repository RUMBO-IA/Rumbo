# RUMBO IA Production Authority V27

Observed: 2026-12-05
Status: OWNER_REAUTHORIZED_STAGED_PRODUCTION_DEPLOYMENT_READY_PENDING_PROMOTION

## Supersession and prior attempt

Canonical registry issue #72 controls production promotion. The owner reauthorization for the single staged production rebuild is [#72 comment 7447029410](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7447029410).

The previous one-use reservation for preview deployment `dpl_7funDDyLazekW8TZS6ppMMfqSJxd` ended in `PROMOTION_ABORTED`. Vercel rejected the promotion endpoint because that deployment had `target=null` (Preview), while the endpoint accepts only `target=production`. The rejected request did not change the canonical alias. The live baseline remains deployment `dpl_961FH2Y7gDi6T2unCTvii6AASvnb` / application SHA `6eeadb84b1dd57f17c4a46891770d2425e83c742`.

This V27 authority and lock supersede the aborted one-use reservation. The prior reservation must not be retried.

## Exact source and staged production deployment

- Exact source branch: `fix/x-profile-link-minimal-20261204`
- Exact application source SHA: `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- Source preview deployment: `dpl_7funDDyLazekW8TZS6ppMMfqSJxd`
- New staged production deployment: `dpl_2fTbkjPsigHpt6yUiaQwnGhcrSfn`
- Staged deployment status: `READY`
- Staged deployment target: `production`
- Staged deployment source SHA: `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- Staged deployment source branch: `fix/x-profile-link-minimal-20261204`
- Vercel project: `rumbo-ia-publica` / `prj_ja64KXsOwlIqUawUyBe8VYu4Gc2i`
- Canonical domain: `rumbo.verso.fans`
- Owner authorization: issue #72 comment `7447029410`
- Production lock: `docs/brand/production_lock_v1.json`, with deployment ID `dpl_2fTbkjPsigHpt6yUiaQwnGhcrSfn`, same source SHA, and same live baseline.

The staged production deployment was created by redeploying the exact pinned preview deployment with target `production`. As Vercel documents, preview-to-production uses a production rebuild and production environment variables; environment-specific behavior must be verified against the public-surface acceptance gates. No source commit or application content was substituted.

## Domain assignment and single-writer boundary

At staging time the Vercel project readback showed:
- `autoAssignCustomDomains=false`
- project alias list empty
- no canonical custom-domain alias supplied in the deployment creation request
- newly staged deployment aliases limited to the generated `.vercel.app` preview/production hostnames

After staging, a fresh canonical alias readback still showed `rumbo.verso.fans` on the exact baseline deployment `dpl_961FH2Y7gDi6T2unCTvii6AASvnb`. Staging did not mutate the canonical domain.

Promotion is still a separate, guarded transaction. The transaction must be performed only after this V27 lock is merged and a new issue #72 marker states `PROMOTION_PREPARED` with the exact five release/baseline identity fields. No separate Vercel alias operation is allowed.

Run **only** the guarded runner, from the repository root on the authorized RUMBO workstation:

```powershell
py -3 -m scripts.production_alias_transaction --scope rumbo-ia --team-id team_B8CYe4o9EUijnkiUnO8T0F8A
```

Use the module invocation so Python resolves the repository's `scripts` namespace from the repository root. Do not invoke the file by path: `py -3 scripts/production_alias_transaction.py` puts the scripts directory first on `sys.path` and can fail its package import before `main()`.

The runner validates the exact latest prepared marker and protected lock, obtains its non-blocking OS file lock, performs the live baseline preflight, promotes only the pinned staged production deployment, and performs the post-promotion lock and public-surface readback before recording `PROMOTION_COMPLETED` or an explicit abort/unverified state.

If the runner returns `FAIL_CLOSED`, if any read is unavailable or ambiguous, if the canonical alias differs from the locked baseline, if an out-of-band alias writer is active or suspected, or if the transaction is interrupted, stop. Never retry an aborted one-use reservation. A fresh owner decision, new protected lock and fresh one-use marker are required.

**Provider limitation:** Vercel domain promotion does not provide a compare-and-swap expected-current deployment precondition. The local OS lock serializes compliant runners on the authorized workstation only; it is not a provider-enforced lock and cannot prevent an out-of-band Vercel UI/API change from another session or host. Do not claim atomicity.

## Authorized effect and acceptance

The only authorized public application delta is the footer X URL to `https://x.com/RumboIAx`. The source change is limited to one URL replacement in `index.html`. No new page, privacy notice, external CTA, route, product behavior, or unrelated public link is authorized.

After the guarded promotion, verify all of the following before reporting completion:
- Vercel canonical alias points to exact deployment `dpl_2fTbkjPsigHpt6yUiaQwnGhcrSfn`
- deployment is `READY`, has target `production`, and Git SHA equals `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- canonical domain returns HTTP 200 without redirects
- full production-surface watcher matches the authorized public HTML and same-origin assets
- homepage footer contains `https://x.com/RumboIAx` exactly once and no `https://x.com/RumboAGI`

## Rollback and reconciliation

Rollback is a separate, explicit transaction. First invalidate pending promotion attempts with a `PROMOTION_ROLLBACK_STARTED` marker, merge the matching protected lock change, verify exact release ownership, and only then restore the baseline through a separately approved operation. Reconcile the lock, README production binding and issue marker together. Never restore over a newer or unexplained deployment.

## Explicit exclusions

No DNS change, project-setting change, OAuth reconnection, social publication/deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, branch-protection weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SOURCE_SHA + LOCKED_PRODUCTION_DEPLOYMENT + LIVE_BASELINE_READBACK + FRESH_EXECUTION_RESERVATION = PRODUCTION_TRANSACTION`
