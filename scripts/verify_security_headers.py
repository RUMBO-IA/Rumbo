import base64, hashlib, json, re
from html.parser import HTMLParser
from pathlib import Path

root = Path(__file__).resolve().parents[1]
config = json.loads((root / "vercel.json").read_text(encoding="utf-8"))
html = (root / "index.html").read_text(encoding="utf-8")
headers = {h["key"]: h["value"] for h in config["headers"][0]["headers"]}
redirects = {(r.get("source"), r.get("destination"), r.get("permanent")) for r in config.get("redirects", [])}
required_redirects = {
    ("/apps/landing-publica", "/", True),
    ("/apps/landing-publica/index.html", "/", True),
}
assert required_redirects <= redirects, f"missing legacy landing redirects: {sorted(required_redirects - redirects)}"
assert config.get("git", {}).get("deploymentEnabled", {}).get("main") is False


class InlineScripts(HTMLParser):
    """Collects the raw body of attribute-less <script> elements (the ones the CSP hash must cover)."""

    def __init__(self):
        super().__init__(convert_charrefs=False)
        self.scripts = []
        self.external_scripts = []
        self._buffer = None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            if not attrs:
                self._buffer = []
            else:
                # Like the browser, keep the first occurrence of each attribute.
                attributes = dict(reversed(attrs))
                if attributes.get("src"):
                    self.external_scripts.append(attributes)

    def handle_startendtag(self, tag, attrs):
        if tag == "script":
            raise SystemExit("self-closing script tag is not allowed")
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag):
        if tag == "script" and self._buffer is not None:
            self.scripts.append("".join(self._buffer))
            self._buffer = None

    def handle_data(self, data):
        if self._buffer is not None:
            self._buffer.append(data)


def has_cookieyes_authorization(attrs, sources):
    nonce = attrs.get("nonce")
    for source in sources:
        match = re.fullmatch(r"'nonce-([A-Za-z0-9+/_-]+={0,2})'", source, re.IGNORECASE | re.ASCII)
        if match and nonce == match[1]:
            return True

    # SRI on this cross-origin script requires a CORS request. The browser
    # verifies the response against the integrity metadata at load time.
    if "crossorigin" not in attrs:
        return False
    integrity = re.findall(r"[^ \t\n\f\r]+", attrs.get("integrity") or "")
    if not integrity:
        return False

    digest_pattern = {
        "sha256": r"[A-Za-z0-9+/_-]{43}=?",
        "sha384": r"[A-Za-z0-9+/_-]{64}",
        "sha512": r"[A-Za-z0-9+/_-]{86}(?:==)?",
    }
    # CSP requires every integrity hash on the script to appear in the policy.
    policy_hashes = {
        (prefix.lower(), digest)
        for prefix, _, digest in (source[1:-1].partition("-") for source in sources
                                  if source.startswith("'") and source.endswith("'"))
    }
    for token in integrity:
        algorithm, _, digest = token.partition("-")
        if (algorithm not in digest_pattern or not re.fullmatch(digest_pattern[algorithm], digest)
                or (algorithm, digest) not in policy_hashes):
            return False
    return True


parser = InlineScripts()
parser.feed(html)
parser.close()
scripts = parser.scripts
assert len(scripts) == 1, f"expected one inline script, got {len(scripts)}"
script_hash = base64.b64encode(hashlib.sha256(scripts[0].encode()).digest()).decode()
csp = headers.get("Content-Security-Policy", "")
if not csp.isascii():
    raise SystemExit("Content-Security-Policy must contain only ASCII characters")

policies = []
for policy in csp.split(","):
    csp_directives = {}
    for part in policy.split(";"):
        # CSP whitespace is space, tab, line feed, form feed, or carriage return.
        tokens = re.findall(r"[^ \t\n\f\r]+", part)
        if tokens:
            # CSP directive names are case insensitive, and the first occurrence wins within each policy.
            csp_directives.setdefault(tokens[0].lower(), set(tokens[1:]))
    policies.append(csp_directives)

COOKIEYES_SCRIPT = "https://cdn-cookieyes.com/client_data/7b543bb9f5d3733c1f7e966ca7392b40/script.js"
cookieyes_scripts = [attrs for attrs in parser.external_scripts if attrs["src"] == COOKIEYES_SCRIPT]
assert cookieyes_scripts, "missing CookieYes script element"
cookieyes_connection_sources = {"https://cdn-cookieyes.com", "https://*.cookieyes.com"}

# Every enforced policy must allow the scripts and connections. A missing
# directive falls back within that policy only; no fallback means no restriction.
for policy in policies:
    script_sources = policy.get("script-src", policy.get("default-src"))
    script_element_sources = policy.get("script-src-elem", script_sources)
    for sources in (script_sources, script_element_sources):
        if sources is not None:
            assert all(source.lower() != "'unsafe-inline'" for source in sources), "unexpected 'unsafe-inline'"
    if script_element_sources is not None:
        assert f"'sha256-{script_hash}'" in script_element_sources, "missing inline script hash in effective script sources"
        assert {"https://cdn-cookieyes.com"} <= script_element_sources, "missing CookieYes script source"
        if any(source.lower() == "'strict-dynamic'" for source in script_element_sources):
            assert all(has_cookieyes_authorization(attrs, script_element_sources) for attrs in cookieyes_scripts), (
                "CookieYes script needs a matching nonce or integrity hashes with strict-dynamic"
            )

    connection_sources = policy.get("connect-src", policy.get("default-src"))
    if connection_sources is not None:
        assert "'self'" in connection_sources, "missing 'self' in effective connection sources"
        assert cookieyes_connection_sources <= connection_sources, "missing CookieYes connection sources"
    if "form-action" in policy:
        assert "'self'" in policy["form-action"], "form-action"

# One enforcing policy is enough to impose each required restriction.
assert any("'self'" in policy.get("script-src", set()) for policy in policies), "missing 'self' in script-src"
for directive in ("script-src-attr", "object-src", "frame-ancestors", "frame-src", "base-uri"):
    assert any(policy.get(directive) == {"'none'"} for policy in policies), directive
for directive in ("form-action", "connect-src", "upgrade-insecure-requests"):
    assert any(directive in policy for policy in policies), directive
assert headers["X-Content-Type-Options"] == "nosniff"
assert headers["X-Frame-Options"] == "DENY"
assert headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
assert headers["Cross-Origin-Resource-Policy"] == "same-site"
assert headers["Strict-Transport-Security"] == "max-age=31536000"
print("SECURITY_HEADERS_PASS", script_hash)
