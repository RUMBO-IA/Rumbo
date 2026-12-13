# RUMBO IA Production Authority V28

Observed: 2026-12-06
Status: LIVE_RELEASE_EFFECT_VERIFIED / AMBIGUOUS_CLIENT_RESPONSE_RECONCILED

## Supersession

This authority supersedes V27's pending-promotion description for the same exact X-footer release. It does **not** retry, recreate, or repeat the provider promotion request.

Canonical registry: [RUMBO-IA/Rumbo issue #72](https://github.com/RUMBO-IA/Rumbo/issues/72).
Original owner authorization: [issue #72 comment 7447029410](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7447029410).
Historical ambiguous client outcome: [issue #72 comment 7447239190](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7447239190).
Read-only evidence observation: [issue #72 comment 7453323686](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7453323686).

## Exact release and current Vercel state

- Project: `rumbo-ia-publica` / `prj_ja64KXsOwlIqUawUyBe8VYu4Gc2i`
- Canonical domain: `rumbo.verso.fans`
- Release deployment: `dpl_2fTbkjPsigHpt6yUiaQwnGhcrSfn`
- Deployment state and target: `READY` / `production`
- Source branch: `fix/x-profile-link-minimal-20261204`
- Application SHA: `e4eb01402924e652f6cc28ae7f1082ab8ef3777f`
- Prior live baseline: `dpl_961FH2Y7gDi6T2unCTvii6AASvnb` / `6eeadb84b1dd57f17c4a46891770d2425e83c742`
- Vercel alias readback for `rumbo.verso.fans` resolves to the exact release deployment; its `updatedAt` readback was `2026-12-06T06:12:59.882Z`.

## Public-surface verification

The following canonical-domain responses were HTTP 200 and byte-for-byte equal to the corresponding source files at the pinned application SHA:

- `/` from `index.html`
- `/openai-support` from `openai-support.html`
- `/openai-privacy` from `openai-privacy.html`
- `/openai-terms` from `openai-terms.html`
- `/privacy` from `privacy.html`
- `/terms` from `terms.html`
- `/styles.css` from `styles.css`

Homepage acceptance:
- `https://x.com/RumboIAx`: exactly one occurrence
- `https://x.com/RumboAGI`: zero occurrences

No redirect was observed for the canonical homepage. The exact release's current live alias, production target, deployment ID, Git SHA and READY state were confirmed by Vercel inspection.

## Ambiguous provider response — truthful adjudication

The authorized workstation runner posted `PROMOTION_EXECUTING` and invoked the Vercel promotion endpoint. Its CLI then returned invalid JSON, and the runner recorded `PROMOTION_ABORTED`. The runner did not complete its own post-promotion verification. That historical marker is immutable evidence of the command-level result and is not rewritten.

A later Vercel inspection established that the canonical alias points to the exact authorized deployment, and the public content verification established that the exact authorized HTML and stylesheet are live. The correct adjudication is therefore a **reconciled production effect**, not a claim that the original runner process returned success.

The protected lock uses terminal state `PROMOTION_COMPLETED` to represent this verified final effect. In this specific case, that state means: *the exact owner-authorized release is live and its public surface has been confirmed by separate inspection after an ambiguous client response*. It does not imply that the original CLI request returned a success payload.

The issue #72 terminal marker with state `PROMOTION_COMPLETED` must be appended only after this lock change is merged and the live-lock plus public-surface verifiers are rerun against the merged lock. The live-lock verifier requires the newest issue marker to match the completed lock. Until that final marker is present, it must fail closed.

## Implementation correction

The guarded runner now treats any provider/client error after the provider write as an **ambiguous outcome**, not proof that no effect occurred:

1. Do not retry the provider write.
2. Perform read-only live-alias and full public-surface verification.
3. If both exact checks pass, record `PROMOTION_COMPLETED` with the ambiguous response and exact deployment and content observations.
4. If either check is unavailable or does not pass, record `PROMOTION_UNVERIFIED` and stop. Never mark it `PROMOTION_ABORTED` after a provider write whose outcome may be unknown.

Preflight failures that occur before any provider write may still be recorded as `PROMOTION_ABORTED`.

## Terminal-state invariants

- `PROMOTION_COMPLETED` is a terminal live-release state.
- The exact release ID/SHA/branch and the original pre-transaction baseline ID/SHA remain bound in the lock.
- The production runner accepts only `PROMOTION_PREPARED`; a completed lock cannot be promoted again.
- Rollback remains a separate transaction requiring a fresh `PROMOTION_ROLLBACK_STARTED` protected lock and matching issue marker.
- The older `RECONCILED` state remains reserved for restoring the prior baseline and must not be reused to describe a completed forward release.
- `main` remains separate from production; Git deployment automation for `main` is not enabled.

## Explicit exclusions

No additional Vercel promotion, alias assignment, rollback, DNS change, Vercel project-setting change, redeployment, branch-protection weakening, credential/OAuth/payment/billing mutation, social publication or external spend is part of this reconciliation.

`PUBLIC_EFFECT_INSPECTION != ORIGINAL_RUNNER_SUCCESS_RESPONSE`
`PROMOTION_COMPLETED = EXACT_AUTHORIZED_RELEASE_LIVE + PUBLIC_SURFACE_VERIFICATION + MATCHING_TERMINAL_LEDGER`
