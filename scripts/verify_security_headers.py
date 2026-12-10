import base64
import hashlib
import json
import re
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
        self._external = None

    def handle_starttag(self, tag, attrs):
        if tag == "script":
            if not attrs:
                self._buffer = []
            else:
                # Like the browser, keep the first occurrence of each attribute.
                attributes = dict(reversed(attrs))
                if attributes.get("src"):
                    self._external = attributes

    def handle_startendtag(self, tag, attrs):
        if tag == "script":
            raise SystemExit("self-closing script tag is not allowed")
        super().handle_startendtag(tag, attrs)

    def handle_endtag(self, tag):
        if tag != "script":
            return
        if self._buffer is not None:
            self.scripts.append("".join(self._buffer))
            self._buffer = None
        if self._external is not None:
            self.external_scripts.append(self._external)
            self._external = None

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
# A comma separates policies, which browsers enforce independently.
assert "," not in csp, "expected a single CSP policy"
csp_directives = {}
for part in csp.split(";"):
    tokens = part.split()
    if tokens:
        name = tokens[0].lower()
        if name in csp_directives:
            raise SystemExit(f"duplicate CSP directive: {name}")
        csp_directives[name] = set(tokens[1:])

script_sources = csp_directives.get("script-src", csp_directives.get("default-src", set()))
# Browsers use the first directive present, even when its source list is empty.
script_element_sources = csp_directives.get("script-src-elem", script_sources)
assert f"'sha256-{script_hash}'" in script_element_sources, "missing inline script hash in effective script sources"
assert "'self'" in script_element_sources
assert all(source.lower() != "'unsafe-inline'" for source in script_sources | script_element_sources)
assert {source.lower() for source in csp_directives.get("script-src-attr", set())} == {"'none'"}

COOKIEYES_SCRIPT = "https://cdn-cookieyes.com/client_data/7b543bb9f5d3733c1f7e966ca7392b40/script.js"
cookieyes_scripts = [attrs for attrs in parser.external_scripts if attrs["src"] == COOKIEYES_SCRIPT]
assert cookieyes_scripts, "missing CookieYes script element"
if any(source.lower() == "'strict-dynamic'" for source in script_element_sources):
    assert all(has_cookieyes_authorization(attrs, script_element_sources) for attrs in cookieyes_scripts), (
        "CookieYes script needs a matching nonce or integrity hashes with strict-dynamic"
    )
else:
    assert any(s == "https://cdn-cookieyes.com" for s in script_element_sources), "missing CookieYes script source"

cookieyes_connection_sources = {"https://cdn-cookieyes.com", "https://*.cookieyes.com"}
assert cookieyes_connection_sources <= csp_directives.get("connect-src", set()), "missing CookieYes connection sources"
for directive in ["object-src", "frame-ancestors", "base-uri"]:
    assert csp_directives.get(directive) == {"'none'"}, directive
assert csp_directives.get("frame-src") in ({"'none'"}, {"https://challenges.cloudflare.com"}), "frame-src"
for directive in ["form-action", "connect-src"]:
    assert "'self'" in csp_directives.get(directive, set()), directive
assert "upgrade-insecure-requests" in csp_directives
assert headers["X-Content-Type-Options"] == "nosniff"
assert headers["X-Frame-Options"] == "DENY"
assert headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
assert headers["Cross-Origin-Resource-Policy"] == "same-site"
assert headers["Strict-Transport-Security"] == "max-age=31536000"
print("SECURITY_HEADERS_PASS", script_hash)
