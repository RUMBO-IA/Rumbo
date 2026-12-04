# RUMBO IA Production Authority V26

Observed: 2026-12-04
Status: OWNER_AUTHORIZED_EXACT_DEPLOYMENT_PENDING_PROMOTION

## Authority decision

Canonical registry issue #72 controls production promotion. Owner authorization receipt [#72 comment 7426579936](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7426579936) authorizes one exact, reversible promotion for the canonical X profile link migration.

## Exact source and deployment

- Source PR: #408, merged into protected `main`
- Application source SHA: `d0cfd878f12070927aa7b0fb194f0b88b0114008`
- Vercel project: `rumbo-ia-publica`
- Deployment: `dpl_4wzW1Q5VCwDinwqmt8Q4unFuL2gb`
- Deployment readback before promotion: `READY`, branch `main`, exact SHA match
- Canonical domain: `rumbo.verso.fans`
- Exact current X URL in the source: `https://x.com/RumboIAx`

## Authorized effect

After this lock is merged into protected main and exact-head gates pass, promote only the already-built deployment above to `rumbo.verso.fans`. Do not rebuild as a substitute for the exact deployment promotion.

The scope is limited to the public X profile destination in the site footer. No other website content, route, product behavior, provider, commercial state, or social publication is authorized by this receipt.

## Rollback

The exact pre-transaction deployment is `dpl_961FH2Y7gDi6T2unCTvii6AASvnb`. If the canonical domain fails exact HTTP 200 and X-link readback after promotion, restore that deployment.

## Current status

- Owner exact authorization: PASS
- Exact source commit on protected main: PASS
- Existing deployment state: READY
- Lock versioned on protected main: PENDING
- Production alias promotion: PENDING
- Post-promotion public readback: PENDING

## Explicit exclusions

No DNS mutation, Upload-Post/OAuth reconnection, social post publication or deletion, YouTube/LinkedIn/Meta mutation, Supabase/payment/billing/credential change, force push, ruleset weakening, bypass, or external spend.

`MAIN_ADVANCE != PRODUCTION_AUTHORITY`
`OWNER_EXACT_AUTHORITY + LOCKED_SHA + LOCKED_DEPLOYMENT + READBACK = PRODUCTION_TRANSACTION`
