from __future__ import annotations

import json
import pathlib
import re
import sys
from html import unescape
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parents[1]
REGISTRY_PATH = pathlib.Path("docs/brand/identity_registry_v1.json")
PRODUCTION_LOCK_PATH = pathlib.Path("docs/brand/production_lock_v1.json")
DISTRIBUTION_LOCK_PATH = pathlib.Path("docs/brand/distribution_lock_v1.json")
PRIMARY = pathlib.Path("index.html")
OPENAI_SUPPORT = pathlib.Path("openai-support.html")
OPENAI_LEGAL = (pathlib.Path("openai-privacy.html"), pathlib.Path("openai-terms.html"))
README = pathlib.Path("README.md")
TRUST_REQUIRED = (
    pathlib.Path("privacy.html"),
    pathlib.Path("terms.html"),
    pathlib.Path("refund.html"),
    pathlib.Path("security.html"),
    pathlib.Path("support.html"),
    pathlib.Path("trust-center.html"),
    pathlib.Path("processing-terms.html"),
    pathlib.Path("subprocessors.html"),
    pathlib.Path("retention.html"),
    pathlib.Path("responsible-ai.html"),
    pathlib.Path("incident-response.html"),
    pathlib.Path("continuity.html"),
    pathlib.Path("support-policy.html"),
    pathlib.Path("status.html"),
)
SECONDARY_REQUIRED = (
    pathlib.Path("apps/landing-publica/index.html"),
    pathlib.Path("apps/landing-publica/index-es.html"),
    pathlib.Path("apps/landing-publica/index-en-openai.html"),
)
SECONDARY_README = pathlib.Path("apps/landing-publica/README.md")
PUBLIC_GLOBS = ("apps/landing-publica/*.html",)
LEGACY_POSITIONING_GLOBS = ("*.html", "apps/landing-publica/*.html")
HUMAN_CONTROL_EXEMPT_NAMES = {
    "privacy.html",
    "terms.html",
    "openai-privacy.html",
    "openai-terms.html",
    "refund.html",
    "processing-terms.html",
    "subprocessors.html",
    "retention.html",
}

REQUIRED_PRIMARY_COLORS = {
    "#171918", "#f2efe7", "#e66a2c", "#54788a",
}
FORBIDDEN_PUBLIC_CLAIMS = (
    "100% secure", "guaranteed roi", "roi guaranteed",
    "guaranteed revenue", "fully autonomous",
)
FORBIDDEN_LEGACY_POSITIONING = (
    "human-controlled ai crm",
    "ai crm and automation",
    "unified crm",
    "crm integration",
    "crm unificado",
    "integración de crm",
    "integracion de crm",
    "integración y sincronización de crm",
    "integracion y sincronizacion de crm",
    "integración y sincronizacion de crm",
    "integracion y sincronización de crm",
)
FORBIDDEN_ALIASES = ("Rumbo AI", "RUMBO.AI", "RumboIA")
HUMAN_CONTROL = re.compile(
    r"human[- ]controlled|human control|control humano|persona aprobando|una persona aprueba",
    re.I,
)


def _normalize(text: str) -> str:
    text = text.casefold().replace("%", " percent ")
    return re.sub(r"[^a-z0-9áéíóúüñ]+", " ", text).strip()


class _LegacyHTMLText(HTMLParser):
    # Inline tags leave text adjacent; separate blocks must not form a claim.
    _boundaries = {
        "address", "article", "aside", "blockquote", "body", "br", "dd", "details", "div",
        "dl", "dt", "fieldset", "figcaption", "figure", "footer", "form",
        "h1", "h2", "h3", "h4", "h5", "h6", "head", "header", "hr", "li",
        "main", "nav", "ol", "p", "pre", "section", "summary", "table", "td", "th",
        "title", "tr", "ul",
    }
    _non_text = {"script", "style"}

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.metadata: list[str] = []
        self._ignored_tag: str | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag in self._non_text:
            self._ignored_tag = tag
            return
        if self._ignored_tag is not None:
            return
        if tag in self._boundaries:
            self.parts.append("\0")

        # HTMLParser already decodes character references in attribute values.
        for name, value in attrs:
            if value is not None and (
                name in {"alt", "aria-label", "title"} or (tag == "meta" and name == "content")
            ):
                self.metadata.append(value)

    def handle_endtag(self, tag: str) -> None:
        if tag == self._ignored_tag:
            self._ignored_tag = None
        elif tag in self._boundaries:
            self.parts.append("\0")

    def handle_data(self, data: str) -> None:
        if self._ignored_tag is None:
            self.parts.append(data)


def _strip_markdown_emphasis(text: str) -> str:
    return re.sub(
        r"(?<!\\)(\*{1,3}|_{1,3})(?=\S)(.+?)(?<=\S)\1",
        r"\2",
        text,
        flags=re.DOTALL,
    )


def _check_legacy_positioning(rel: pathlib.Path, text: str, errors: list[str]) -> None:
    if rel.suffix.lower() == ".html":
        parser = _LegacyHTMLText()
        parser.feed(text)
        parser.close()
        # Scan each text block and metadata value separately.
        displayed = "".join(parser.parts).split("\0") + parser.metadata
    else:
        displayed = [unescape(_strip_markdown_emphasis(text))]
    normalized = [_normalize(part) for part in displayed]
    for legacy in FORBIDDEN_LEGACY_POSITIONING:
        phrase = _normalize(legacy)
        if any(phrase in part for part in normalized):
            errors.append(f"legacy public positioning present in {rel.as_posix()}: {legacy}")
    if rel == OPENAI_SUPPORT:
        for legacy in (
            "ai crm and automation for small businesses",
            "one operating layer for customer work",
        ):
            if any(legacy in part for part in normalized):
                errors.append(f"openai-support contains legacy CRM-only semantic: {legacy}")


def _contains_alias(text: str, alias: str) -> bool:
    """Match rendered public aliases, not emphasis delimiters or embedded handles.

    HTML entities and non-breaking spaces are decoded first. Newlines are left
    intact so adjacent lines do not form an alias.
    """
    rendered = unescape(text).replace("\u00a0", " ").replace("\t", " ")
    rendered = _strip_markdown_emphasis(rendered)
    token_pattern = rf"(?<![A-Za-z0-9@_]){re.escape(alias)}(?![A-Za-z0-9_])"
    return re.search(token_pattern, rendered, flags=re.IGNORECASE) is not None


def load_registry(root: pathlib.Path = ROOT) -> dict:
    path = root / REGISTRY_PATH
    if not path.is_file():
        raise ValueError(f"missing brand identity registry: {REGISTRY_PATH}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        raise ValueError("unsupported brand identity registry schema_version")
    roles = data.get("roles")
    identities = data.get("identities")
    non_canonical = data.get("non_canonical")
    if not isinstance(roles, list) or not roles or len(set(roles)) != len(roles):
        raise ValueError("registry roles must be a non-empty unique list")
    if not all(isinstance(role, str) and role.strip() for role in roles):
        raise ValueError("registry roles must be non-empty strings")
    if not isinstance(identities, dict) or not identities:
        raise ValueError("registry identities must be a non-empty object")
    if not isinstance(non_canonical, list) or not all(isinstance(v, str) and v.strip() for v in non_canonical):
        raise ValueError("registry non_canonical must be a list of non-empty strings")
    role_set = set(roles)
    for name, allowed in identities.items():
        if not isinstance(name, str) or not name.strip():
            raise ValueError("registry identity names must be non-empty strings")
        if not isinstance(allowed, list) or not allowed or len(set(allowed)) != len(allowed):
            raise ValueError(f"invalid roles for identity: {name}")
        if not set(allowed) <= role_set:
            raise ValueError(f"unknown role binding for identity: {name}")
    overlap = {name.casefold() for name in identities} & {name.casefold() for name in non_canonical}
    if overlap:
        raise ValueError(f"canonical/non-canonical overlap: {sorted(overlap)}")
    return data


def load_production_lock(root: pathlib.Path = ROOT) -> dict:
    path = root / PRODUCTION_LOCK_PATH
    if not path.is_file():
        raise ValueError(f"missing production authority lock: {PRODUCTION_LOCK_PATH}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("schema_version") != 1:
        raise ValueError("unsupported production lock schema_version")
    if data.get("registry_issue") != "RUMBO-IA/Rumbo#72":
        raise ValueError("production lock must bind canonical registry RUMBO-IA/Rumbo#72")
    comment_id = data.get("owner_authorization_comment_id")
    if not isinstance(comment_id, int) or comment_id <= 0:
        raise ValueError("production lock owner authorization comment id invalid")
    app_sha = data.get("application_sha")
    if not isinstance(app_sha, str) or re.fullmatch(r"[0-9a-f]{40}", app_sha) is None:
        raise ValueError("production lock application_sha must be lowercase 40-hex")
    deployment_id = data.get("deployment_id")
    if not isinstance(deployment_id, str) or re.fullmatch(r"dpl_[A-Za-z0-9]+", deployment_id) is None:
        raise ValueError("production lock deployment_id invalid")
    source_branch = data.get("source_branch")
    if not isinstance(source_branch, str) or re.fullmatch(r"[A-Za-z0-9._/-]+", source_branch) is None:
        raise ValueError("production lock source_branch invalid")
    transaction_state = data.get("transaction_state")
    if transaction_state not in {"PROMOTION_PREPARED", "PROMOTION_ROLLBACK_STARTED", "PROMOTION_COMPLETED", "RECONCILED"}:
        raise ValueError("production lock transaction_state invalid")
    if transaction_state != "RECONCILED":
        baseline_sha = data.get("pre_transaction_application_sha")
        if not isinstance(baseline_sha, str) or re.fullmatch(r"[0-9a-f]{40}", baseline_sha) is None:
            raise ValueError("production lock pre_transaction_application_sha must be lowercase 40-hex")
        baseline_deployment = data.get("pre_transaction_deployment_id")
        if not isinstance(baseline_deployment, str) or re.fullmatch(r"dpl_[A-Za-z0-9]+", baseline_deployment) is None:
            raise ValueError("production lock pre_transaction_deployment_id invalid")
        if baseline_sha == app_sha or baseline_deployment == deployment_id:
            raise ValueError("production lock baseline must differ from the release target")
    domain = data.get("domain")
    if not isinstance(domain, str) or re.fullmatch(r"[A-Za-z0-9.-]+\.[A-Za-z]{2,}", domain) is None:
        raise ValueError("production lock domain invalid")
    if data.get("status") != "AUTHORIZED":
        raise ValueError("production lock status must be AUTHORIZED")
    if data.get("invariant") != "MAIN_ADVANCE != PRODUCTION_AUTHORITY":
        raise ValueError("production lock invariant invalid")
    return data


def load_distribution_lock(root: pathlib.Path = ROOT) -> dict:
    path = root / DISTRIBUTION_LOCK_PATH
    if not path.is_file():
        raise ValueError(f"missing distribution lock: {DISTRIBUTION_LOCK_PATH}")
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if data.get("schema_version") != 1 or data.get("registry_issue") != "RUMBO-IA/Rumbo#72":
        raise ValueError("distribution lock must bind schema v1 and canonical registry")
    required = data.get("required_channels")
    channels = data.get("channels")
    if not isinstance(required, list) or not required or not isinstance(channels, dict):
        raise ValueError("distribution lock required_channels/channels invalid")
    if any(name not in channels for name in required):
        raise ValueError("distribution lock missing required channel")
    status = data.get("overall_status")
    if status not in {"PARTIAL_PASS", "PASS"}:
        raise ValueError("distribution lock overall_status invalid")
    if status == "PASS":
        for name in required:
            state = channels[name]
            if any(state.get(field) != "PASS" for field in ("binding", "profile_alignment", "readback")):
                raise ValueError(f"distribution PASS forbidden while required channel incomplete: {name}")
    if data.get("invariant") != "DISTRIBUTION_PASS_REQUIRES_ALL_REQUIRED_CHANNELS_PASS":
        raise ValueError("distribution lock invariant invalid")
    return data


def admit_identity(name: str, role: str, root: pathlib.Path = ROOT) -> tuple[str, str]:
    try:
        data = load_registry(root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return "SAFE_STOP", f"registry_invalid:{exc}"
    if role not in data["roles"]:
        return "SAFE_STOP", "unknown_role"
    if name.casefold() in {value.casefold() for value in data["non_canonical"]}:
        return "SAFE_STOP", "non_canonical"
    canonical_name = next((key for key in data["identities"] if key.casefold() == name.casefold()), None)
    if canonical_name is None:
        return "SAFE_STOP", "unknown_identity"
    if role not in data["identities"][canonical_name]:
        return "SAFE_STOP", "role_not_allowed"
    return "PASS", "authorized_identity_role"


def _read_required(root: pathlib.Path, rel: pathlib.Path, errors: list[str]) -> str:
    path = root / rel
    if not path.is_file():
        errors.append(f"required public surface missing: {rel.as_posix()}")
        return ""
    return path.read_text(encoding="utf-8-sig")


def _public_surfaces(root: pathlib.Path) -> list[pathlib.Path]:
    rels = [PRIMARY, OPENAI_SUPPORT, *OPENAI_LEGAL, README, *TRUST_REQUIRED, *SECONDARY_REQUIRED, SECONDARY_README]
    seen = set(rels)
    for pattern in PUBLIC_GLOBS:
        for path in sorted(root.glob(pattern)):
            rel = path.relative_to(root)
            if rel not in seen:
                rels.append(rel)
                seen.add(rel)
    return [root / rel for rel in rels if (root / rel).is_file()]


def _check_surface(
    root: pathlib.Path,
    path: pathlib.Path,
    text: str,
    registry: dict,
    errors: list[str],
    *,
    require_human_control: bool,
) -> None:
    rel = path.relative_to(root).as_posix()
    low = text.casefold()
    normalized = _normalize(text)
    if "rumbo ia" not in low:
        errors.append(f"canonical name RUMBO IA missing: {rel}")
    if require_human_control and not HUMAN_CONTROL.search(text):
        errors.append(f"human-control positioning missing: {rel}")
    for alias in FORBIDDEN_ALIASES:
        if _contains_alias(text, alias):
            errors.append(f"non-canonical public alias present in {rel}: {alias}")
    for denied in registry["non_canonical"]:
        if _contains_alias(text, denied):
            errors.append(f"non-canonical brand present in {rel}: {denied}")
    for claim in FORBIDDEN_PUBLIC_CLAIMS:
        if _normalize(claim) in normalized:
            errors.append(f"unsupported public claim present in {rel}: {claim}")
    _check_legacy_positioning(path.relative_to(root), text, errors)


def verify(root: pathlib.Path = ROOT) -> list[str]:
    errors: list[str] = []
    try:
        registry = load_registry(root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"brand identity registry invalid: {exc}"]
    try:
        production_lock = load_production_lock(root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"production authority lock invalid: {exc}"]
    try:
        load_distribution_lock(root)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        return [f"distribution lock invalid: {exc}"]

    required = [PRIMARY, OPENAI_SUPPORT, *OPENAI_LEGAL, README, *TRUST_REQUIRED, *SECONDARY_REQUIRED, SECONDARY_README]
    texts = {rel: _read_required(root, rel, errors) for rel in required}
    if errors:
        return errors

    legacy_seen: set[pathlib.Path] = set()
    for path in _public_surfaces(root):
        legacy_seen.add(path.relative_to(root))
        require_human_control = path.name.casefold() not in HUMAN_CONTROL_EXEMPT_NAMES
        _check_surface(
            root,
            path,
            path.read_text(encoding="utf-8-sig"),
            registry,
            errors,
            require_human_control=require_human_control,
        )

    for pattern in LEGACY_POSITIONING_GLOBS:
        for path in sorted(root.glob(pattern)):
            if not path.is_file():
                continue
            rel = path.relative_to(root)
            if rel in legacy_seen:
                continue
            legacy_seen.add(rel)
            _check_legacy_positioning(rel, path.read_text(encoding="utf-8-sig"), errors)

    support = texts[OPENAI_SUPPORT].casefold()
    for required_phrase in (
        "operational ai systems",
        "revenue recovery",
        "agent reliability",
        "guardian",
        "human control",
    ):
        if required_phrase not in support:
            errors.append(f"openai-support missing current brand semantic: {required_phrase}")

    primary = texts[PRIMARY]
    primary_low = primary.casefold()
    if "vista candidata" in primary_low:
        errors.append("primary site contains stale candidate wording that denies current production")
    missing_colors = sorted(color for color in REQUIRED_PRIMARY_COLORS if color not in primary_low)
    if missing_colors:
        errors.append(f"primary site missing canonical colors: {missing_colors}")
    if "datos simulados" not in primary.casefold() and "demo" not in primary.casefold():
        errors.append("primary site must visibly label demonstration/simulated data")

    readme = texts[README].casefold()
    if "main" not in readme or "production" not in readme:
        errors.append("README must preserve main-vs-production release posture")
    for required_phrase in ("operational ai systems", "revenue recovery", "agent reliability", "guardian"):
        if required_phrase not in readme:
            errors.append(f"README missing current brand semantic: {required_phrase}")
    for legacy_phrase in (
        "human-controlled ai crm and automation for small businesses in latin america",
        "human-controlled ai crm and workflow automation for small businesses in latin america",
        "helps small businesses organize customer conversations",
    ):
        if legacy_phrase in readme:
            errors.append("README contains legacy CRM/LATAM positioning")
    for field in ("domain", "application_sha", "deployment_id"):
        value = str(production_lock[field]).casefold()
        if value not in readme:
            errors.append(f"README production release posture does not match authorized lock: {field}")

    secondary_readme = texts[SECONDARY_README].casefold()
    if "producción" not in secondary_readme and "production" not in secondary_readme:
        errors.append("secondary landing README must state publication/production authority boundary")
    if "recibo" not in secondary_readme and "receipt" not in secondary_readme:
        errors.append("secondary landing README must bind promotion to a publication receipt")

    return errors


if __name__ == "__main__":
    failures = verify()
    if failures:
        for failure in failures:
            print(f"FAIL: {failure}")
        sys.exit(1)
    print("PASS: RUMBO brand contract")
