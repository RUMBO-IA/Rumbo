# RUMBO IA Production Promotion Candidate — 2026-10-01

Status: CANDIDATE / NO_GO_PENDING_EXPLICIT_PRODUCTION_AUTHORITY

- Candidate source: `main@68c633a19c0db72038c1436e5efa0ad53d162e95`
- Candidate preview: `dpl_3PEs1WgST84RmiKnCsd1B2wztLGT` — READY
- Preview root readback: HTTP 200
- Exact-head Public privacy gate: SUCCESS
- Exact-head Vercel status: SUCCESS
- Source contains `privacy.html`, `terms.html`, `styles.css`, and `security.html`.
- Candidate positioning: Operational AI / Revenue Recovery / Agent Reliability / Guardian.
- Current production deployment: `dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK`
- Current production source: `34c625c65e047fdec06a5bef7064d2de6bed48ba`
- Current production classification: READY / LEGACY_POSITIONING / PROVENANCE_DRIFT.
- PR #182 remains forensic reconstruction evidence for the old production application.
- PR #182 is not the preferred future brand-production candidate.
- Protected-preview clean-URL readback remains NOT_PROVEN_AUTH_GATE.
- Explicit production-promotion authority is NOT_PRESENT.
- No alias, DNS, billing, or production mutation was executed.
- `TECHNICAL_CANDIDATE != PRODUCTION_AUTHORITY`
- `PREVIEW_READY != PRODUCTION_GO`
- `DIRECT_MAIN_WRITE=NO`
- `PRODUCTION_PROMOTION=NO_GO`
- `NEW_EXTERNAL_SPEND_USD=0`

<!-- coderabbit-ai-generated:v1 -->

<!-- coderabbit-ai-generated-section:v1:1ea77f4641d7741d609f140b1dfd7b161150eb718a39d4b40f2dd8bf48762566 -->

## Promotion prerequisites

The recorded candidate remains **NO_GO**. Its source lacks `trust-center.html` and `support.html`, both required by the current production surface watch for this SHA. Before changing the protected lock or promoting, select a candidate whose exact source contains every route and same-origin stylesheet the watch requires, including those two files. If retaining the recorded candidate, first obtain explicit approval for a policy reconciliation that defines the watched surface for that exact SHA and verifies the revised watch against the staged deployment.

1. Obtain explicit production-promotion authority bound to the exact candidate SHA and production target. Verify the staged production deployment and capture the current live baseline.
2. As one protected change, update [the production lock](production_lock_v1.json) to `AUTHORIZED` / `PROMOTION_PREPARED`. Record the candidate's `application_sha`, `deployment_id`, `source_branch` and authorized target, plus the live baseline's `pre_transaction_application_sha` and `pre_transaction_deployment_id`. Set `owner_authorization_comment_id` to the new owner authorization receipt on canonical issue #72 for this exact candidate SHA and target.

   In the same change, add the candidate SHA, deployment and target to the [README production binding](../../README.md) as **prepared**, and cite the same issue #72 authorization receipt. Keep the existing live baseline binding and its receipt in place until step 4 succeeds.

   Require a fresh `PROMOTION_PREPARED` marker on issue #72 with the same release and baseline identities before proceeding.
3. After the protected lock change is merged and the fresh marker is in place, run only the [guarded promotion runner](production_authority_v27.md#domain-assignment-and-single-writer-boundary) from the repository root in the authorized owner session. Use the documented module invocation (`py -3 -m scripts.production_alias_transaction`) with the options for the authorized target. The runner applies the pinned staged deployment; no separate alias operation is allowed. If the runner stops or reports an unverified result, stop and follow the authority procedure.
4. Perform immediate remote readback of the exact deployment and run the full production surface watch against the canonical domain. Require `PASS` without `SOURCE_MISSING` or `DRIFT` before recording completion. Only after the readback and watch pass, update the README live binding to the verified candidate and its authorization receipt. Capture the rollback receipt and coordinate the final transaction state in the protected lock, README and issue #72.

<!-- /coderabbit-ai-generated:v1 -->

Note on completion ordering: the guarded runner (`scripts/production_alias_transaction.py`) performs the required remote readback checks before posting `PROMOTION_COMPLETED` to issue #72, which satisfies this verification step. If any subsequent scheduled production surface watch fails after `PROMOTION_COMPLETED` is recorded, do not treat every failure as confirmed drift—distinguish `NOT_VERIFIED` (e.g., transient network errors) from confirmed drift by investigating and performing a fresh readback before deciding whether rollback is necessary. If rollback is confirmed necessary, follow the guarded rollback procedure in `docs/brand/production_authority_v27.md`: post a `PROMOTION_ROLLBACK_STARTED` marker on issue #72, merge the matching protected lock change, and verify exact release ownership before restoring the prior authorized production alias; stop without restoring if ownership does not match or a newer or unexplained deployment owns the alias.

