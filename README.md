# RUMBO IA

[![Public privacy gate](https://github.com/RUMBO-IA/Rumbo/actions/workflows/privacy-gate.yml/badge.svg?branch=main)](https://github.com/RUMBO-IA/Rumbo/actions/workflows/privacy-gate.yml)

**Operational AI Systems** with human control, explicit boundaries and verifiable outcomes.

RUMBO IA builds operational AI systems across three public pillars: **Revenue Recovery**, **Agent Reliability**, and **Guardian**. Sensitive actions remain human-supervised, and public claims stay bounded to evidence that can be read back and verified.

## Brand governance

RUMBO brand identity, naming roles, claim classes and publication guardrails are governed by [`docs/brand/BRAND_SYSTEM_V1.md`](docs/brand/BRAND_SYSTEM_V1.md) and the machine-readable [`docs/brand/identity_registry_v1.json`](docs/brand/identity_registry_v1.json). Generated or publishable identity names must pass the fail-closed brand admission contract; unknown or explicitly non-canonical names are not implicitly authorized.

## Engineering controls

The public repository keeps consequential behavior behind explicit verification boundaries:

- sensitive business actions remain human-supervised;
- the public privacy gate runs on branch pushes and on pull requests targeting `main`;
- CI checks public privacy invariants, commercial-offer coherence, security-header configuration, and the RUMBO brand contract on governed brand/public surfaces;
- repository security and reporting rules are documented in [`SECURITY.md`](SECURITY.md).

## Release posture

This repository distinguishes the mutable Git `main` branch from production traffic. The current `main` head is intentionally not hardcoded here; GitHub is the source of truth for the branch head. The canonical production binding for `rumbo.verso.fans` is application commit `e4eb01402924e652f6cc28ae7f1082ab8ef3777f` through Vercel deployment `dpl_2fTbkjPsigHpt6yUiaQwnGhcrSfn`, branch `fix/x-profile-link-minimal-20261204`, as originally authorized by canonical registry issue #72 comment `7447029410`. Vercel readback now maps the canonical domain to that exact READY production deployment, and the independently fetched live homepage, five legacy HTML routes and `styles.css` match the pinned source. The homepage contains `https://x.com/RumboIAx` exactly once and no prior X destination. The terminal production lock state `PROMOTION_COMPLETED` records the independently verified effect; it does not claim that the original runner received a successful provider response. The ambiguous-response reconciliation and fail-closed behavior are documented in `docs/brand/production_authority_v28.md` and the current transaction receipt on issue #72.

Changes to `main` do not automatically promote production: Git deployments for `main` are disabled, and production promotion is explicit and subject to the Safe Merge Authority gates.

## Current status

The core product is built and controlled commercial pilots are being prepared.

RUMBO IA is bootstrapped, founder-operated in Argentina and currently pre-revenue.

## Public links

- Website: https://rumbo.verso.fans
- Trust Center: https://rumbo.verso.fans/trust-center
- AI Workflow Reliability Reference: https://sebastian-ai-workflow-reliability.miniup.app/

## Commercial entry

Revenue Recovery Sprint: one bounded commercial workflow, 14 calendar days, USD 149 one-time before kickoff. Scope is written before execution, a baseline is established before outcome claims, sensitive actions remain human-supervised, and no ROI is guaranteed. Any continuation is agreed separately.

Pilot intake: https://form.typeform.com/to/Tu3D3tVo

## Founder

Sebastián

Founder · Product & AI Systems Operator

## Contact

sebastian@rumbo.verso.fans
