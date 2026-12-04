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

The minimal release is deliberately based on the currently served application instead of the newer main application tree. It introduces no new page, privacy notice, external demo CTA, route, product behavior, or unrelated public content. The release commit is kept on its versioned branch. The production surface watch uses a full-history checkout so it can inspect the exact application SHA.

## Authorized effect

After this lock is merged into protected `main`, all required exact-head gates pass, and a reviewer who is not the author approves the change, promote only the READY deployment above to `rumbo.verso.fans`. Do not rebuild as a substitute for exact deployment promotion.

The only authorized public application delta is the footer X URL. No other application content, route, product behavior, external link, provider, commercial state, or social publication is authorized.

## Readback

The post-promotion verification must confirm:
- Vercel's canonical alias points to the exact deployment ID
- deployment target is `production` and state is `READY`
- deployment Git SHA equals the application SHA above
- canonical domain returns HTTP 200 without redirects
- the full production-surface watcher matches the authorized source bytes for the legacy base HTML routes and same-origin stylesheets
- the home page contains the new X URL exactly once and contains no prior X destination

## Rollback and lock reconciliation

If alias, deployment metadata, HTTP status, or public-surface readback fails:
1. restore the exact pre-transaction deployment captured in the production lock at the merge base of this release PR;
2. verify the canonical domain is again serving the pre-transaction application;
3. post a rollback event to issue #72 with the observed alias, deployment ID, and timestamps;
4. open a normal protected-main PR restoring `production_lock_v1.json` to the complete pre-transaction application SHA, deployment ID, and owner-authorization reference taken together from that same merge-base lock snapshot and its linked owner receipt;
5. merge only after the standard required checks and approval by a reviewer who is not the author;
6. rerun the live production-lock verifier and public production-surface verifier.

Immediately after alias rollback and until lock reconciliation merges, the live-lock verifier is expected to report `FAIL_CLOSED`. This is an explicit recovery state, not a reason to bypass verification. Rollback is not reconciled until both the live alias and the production lock match the same pre-transaction authority snapshot.

## Current status

- Owner exact authorization for minimal artifact: PASS
- Minimal source commit and single-file diff: PASS
- Exact Vercel deployment state: READY
- Production lock updated in PR #410: PENDING
- Protected-main non-author review: PENDING
- Production alias promotion: PENDING
- Full post-promotion public readback: PENDING

## Explicit exclusions

No DNS mutation, Upload-Post/OAuth reconnection, social post publication or deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, ruleset weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SHA + LOCKED_DEPLOYMENT + READBACK = PRODUCTION_TRANSACTION`
