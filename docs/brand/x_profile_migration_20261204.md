# X profile link migration — 2026-12-04

- Canonical company X profile: https://x.com/RumboIAx
- Canonical handle: @RumboIAx
- Superseded URL for current public navigation: https://x.com/RumboAGI
- Verification: the signed-in X browser session displayed the profile @RumboIAx on 2026-12-04.
- Scope: current website navigation, current GitHub organization/profile links, and active product/public landing surfaces.
- Historical audit snapshots and recovery messages retain their original account observations as historical evidence; they are not current navigation targets and are not rewritten.

PUBLIC_LINK_CANONICAL=https://x.com/RumboIAx
OLD_PUBLIC_LINK_RETIRED_FROM_CURRENT_SURFACES=true

## Vercel deployment boundary — 2026-12-04

- Project: `rumbo-ia-publica` (`prj_ja64KXsOwlIqUawUyBe8VYu4Gc2i`).
- Preview deployments: enabled for isolated PR previews; SSO protection remains enabled for previews.
- Git-provider automatic deployment creation remains disabled; `vercel.json` keeps the production branch `main` disabled pending the controlled promotion gate.
- No production deployment was promoted and no custom-domain alias was reassigned during this migration.
- `rumbo.verso.fans` remains attached and verified, but its served HTML still needs production readback after an authorized promotion.
