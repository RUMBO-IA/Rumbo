import base64
import hashlib
import json
import re
from html.parser import HTMLParser
from pathlib import Path


COOKIEYES_SCRIPT = "https://cdn-cookieyes.com/client_data/7b543bb9f5d3733c1f7e966ca7392b40/script.js"
CSP_KEYWORDS = {"'self'", "'none'", "'unsafe-inline'", "'strict-dynamic'"}


class ScriptParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.inline_scripts: list[str] = []
        self.sources: list[str] = []
        self._body: list[str] | None = None

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag != "script":
            return
        self.sources.extend(value for key, value in attrs if key == "src" and value is not None)
        if not attrs:
            self._body = []

    def handle_data(self, data: str) -> None:
        if self._body is not None:
            self._body.append(data)

    def handle_endtag(self, tag: str) -> None:
        if tag == "script" and self._body is not None:
            self.inline_scripts.append("".join(self._body))
            self._body = None


def parse_csp(policy: str) -> dict[str, list[str]]:
    assert policy.isascii(), "CSP must contain only ASCII characters"
    directives: dict[str, list[str]] = {}
    for segment in policy.split(";"):
        parts = re.findall(r"[^\t\n\f\r ]+", segment)
        if not parts:
            continue
        name, *tokens = parts
        name = name.lower()
        assert name not in directives, f"duplicate CSP directive: {name}"
        directives[name] = [token.lower() if token.lower() in CSP_KEYWORDS else token for token in tokens]
    return directives


def verify(root: Path) -> str:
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

    parser = ScriptParser()
    parser.feed(html)
    parser.close()
    scripts = parser.inline_scripts
    assert len(scripts) == 1, f"expected one inline script, got {len(scripts)}"
    script_hash = base64.b64encode(hashlib.sha256(scripts[0].encode("utf-8")).digest()).decode()
    directives = parse_csp(headers.get("Content-Security-Policy", ""))

    for name in ("default-src", "script-src", "script-src-attr", "script-src-elem"):
        assert "'unsafe-inline'" not in directives.get(name, []), f"{name} 'unsafe-inline'"
    for name in ("script-src", "script-src-elem"):
        if name == "script-src-elem" and name not in directives:
            continue
        sources = directives.get(name, [])
        assert f"'sha256-{script_hash}'" in sources, f"{name} hash"
        assert any(source == "https://cdn-cookieyes.com" for source in sources), f"{name} CookieYes CDN"
    assert "'self'" in directives["script-src"], "script-src 'self'"
    # With strict-dynamic the browser ignores host sources for parser-inserted scripts.
    effective_script_directive = "script-src-elem" if "script-src-elem" in directives else "script-src"
    assert "'strict-dynamic'" not in directives[effective_script_directive], (
        f"{effective_script_directive} 'strict-dynamic'"
    )
    assert "'none'" in directives.get("script-src-attr", []), "script-src-attr 'none'"

    assert COOKIEYES_SCRIPT in parser.sources
    assert "https://*.cookieyes.com" in directives.get("connect-src", []), "connect-src CookieYes wildcard"
    for name, token in (
        ("object-src", "'none'"),
        ("frame-ancestors", "'none'"),
        ("frame-src", "'none'"),
        ("base-uri", "'none'"),
        ("form-action", "'self'"),
        ("connect-src", "'self'"),
    ):
        assert token in directives.get(name, []), f"{name} {token}"
    assert "upgrade-insecure-requests" in directives, "upgrade-insecure-requests"
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Permissions-Policy"] == "camera=(), microphone=(), geolocation=()"
    assert headers["Cross-Origin-Resource-Policy"] == "same-site"
    assert headers["Strict-Transport-Security"] == "max-age=31536000"
    return script_hash


def main() -> None:
    root = Path(__file__).resolve().parents[1]
    print("SECURITY_HEADERS_PASS", verify(root))


if __name__ == "__main__":
    main()
