# RUMBO IA Social Authority V26 — X profile migration

Observed: 2026-12-04
Status: X_PUBLIC_PROFILE_VERIFIED / PUBLISHING_CONNECTION_PENDING_REAUTH

## Current X profile readback

- Public profile: [https://x.com/RumboIAx](https://x.com/RumboIAx)
- Handle: `@RumboIAx`
- Display name: `RUMBO IA`
- Readback source: authenticated browser profile readback
- Readback time: `2026-12-04T17:41:00-03:00`
- Current binding record: `docs/brand/current_social_profile_binding_v1.json`
- Profile binding schema: `docs/brand/current_social_profile_binding_schema_v1.json`

## Publishing connection status

Upload-Post profile `rumboia` still reads its X connection as the previously connected handle / legacy display name. The provider reports `reauth_required=false`, but that connection is not the current public X identity. It must not be used for new X publication until the user completes the account reconnection flow and a fresh provider readback confirms `@RumboIAx`.

No post, reply, test post, profile mutation, deletion, or other social publication was executed during this migration.

## Historical evidence boundary

Historical distribution and publication-observation records retain the account identity they actually observed. They are not rewritten to describe the current X profile. New publication receipts and observations after the cutover use the current profile binding and the current X URL.

## Production website boundary

The currently authorized production artifact is the minimal footer-only release recorded in `docs/brand/production_lock_v1.json`. Its exact source, effect, rollback and lock-reconciliation procedure are documented in `docs/brand/production_authority_v26.md` and [owner receipt #7426897032](https://github.com/RUMBO-IA/Rumbo/issues/72#issuecomment-7426897032).

## Safety / spend

No credentials or cookies were extracted. No DNS, provider, payment, or billing mutation occurred. External spend: USD 0.
