# RUMBO IA Production Authority V26

Observed: 2026-12-04
Status: OWNER_AUTHORIZED_MINIMAL_X_FOOTER_RELEASE_PENDING_PROMOTION

## Authority decision

Canonical registry issue #72 controls production promotion. The current owner authorization is [#72 comment 7426897032](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7426897032), which supersedes the earlier artifact pointer in comment #7426579936.

## Exact source and deployment

- Source branch: `fix/x-profile-link-minimal-20261204`
- Application source SHA: `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- Source parent: current production application SHA the exact pre-transaction application SHA recorded in the prior canonical production lock and owner authority receipt #6001040749
- Source delta: exactly one file (`index.html`), exactly one footer URL replacement
- Current production link replaced: the old X footer destination
- New X footer destination: `https://x.com/RumboIAx`
- Vercel project: `rumbo-ia-publica`
- Deployment: `dpl_7funDDyLazekW8TZS6ppMMfqSJxd`
- Deployment readback: `READY`, exact branch and exact SHA match
- Canonical domain: `rumbo.verso.fans`
- Pre-transaction deployment: the exact pre-transaction deployment recorded in the prior canonical production lock and owner authority receipt #6001040749

The minimal commit has been intentionally based on the existing production revision, not on the newer main application tree. The resulting artifact does not introduce Trust Center pages, a revised privacy notice, or a new external demo CTA. The source commit remains reachable from the repository through its versioned release branch; the production-surface-watch workflow fetches full history and all branch refs so the exact source can be inspected by SHA.

## Authorized effect

After this lock is merged into protected `main` and its required exact-head checks plus one independent review pass, promote only the READY deployment above to `rumbo.verso.fans`. Do not rebuild as a substitute for exact deployment promotion.

The only public application delta authorized by this receipt is the footer X URL. No other application content, route, product behavior, external link, provider, commercial state, or social publication is authorized.

## Readback

The post-promotion verification must include:
- Vercel alias points to the exact deployment ID
- deployment target is `production` and state `READY`
- deployment Git SHA equals the application SHA above
- canonical domain returns HTTP 200 without redirects
- full public production-surface watcher matches source bytes for the base HTML routes and same-origin stylesheets
- exact X URL is present once in the home page and the prior URL is absent

## Rollback and lock reconciliation

If alias, deployment metadata, HTTP status, or public surface readback fails:
1. restore the exact pre-transaction deployment the exact pre-transaction deployment recorded in the prior canonical production lock and owner authority receipt #6001040749 first;
2. verify the canonical domain is again serving the prior deployment and its prior X link;
3. post a rollback event to issue #72 with the observed alias, deployment ID, and timestamps;
4. open a normal protected-main PR restoring `production_lock_v1.json` to application SHA the exact pre-transaction application SHA recorded in the prior canonical production lock and owner authority receipt #6001040749, deployment the exact pre-transaction deployment recorded in the prior canonical production lock and owner authority receipt #6001040749, and previous owner authority receipt #6001040749;
5. merge only after the standard gates and independent approval;
6. rerun the live production-lock verifier and public production-surface verifier.

Immediately after alias rollback and until the lock-reconciliation PR merges, the live-lock verifier is expected to report `FAIL_CLOSED`; this is an explicit recovery state, not a reason to bypass the verifier. The rollback is not considered reconciled until both the live alias and lock match the previous deployment.

## Current status

- Owner exact authorization for minimal artifact: PASS
- Minimal source commit and single-file diff: PASS
- Exact Vercel deployment state: READY
- Production lock updated in PR #410: PENDING
- Protected-main independent review: PENDING
- Production alias promotion: PENDING
- Full post-promotion public readback: PENDING

## Explicit exclusions

No DNS mutation, Upload-Post/OAuth reconnection, social post publication or deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, ruleset weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SHA + LOCKED_DEPLOYMENT + READBACK = PRODUCTION_TRANSACTION`
