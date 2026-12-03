import json
import shutil
import tempfile
import unittest
from pathlib import Path

if __package__:
    from .verify_security_headers import verify
else:
    from verify_security_headers import verify


ROOT = Path(__file__).resolve().parents[1]
DIGEST = "JYugNwFi/uy8GX2Wr84YKL/ciF497MC4y1fvoqGf8Tc="
CDN = "https://cdn-cookieyes.com"
WILDCARD = "https://*.cookieyes.com"
SCRIPT_URL = f"{CDN}/client_data/7b543bb9f5d3733c1f7e966ca7392b40/script.js"


class VerifySecurityHeadersTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        for name in ("vercel.json", "index.html"):
            shutil.copy2(ROOT / name, self.root / name)
        self.config_path = self.root / "vercel.json"
        self.html_path = self.root / "index.html"
        self.config = json.loads(self.config_path.read_text(encoding="utf-8"))
        self.headers = self.config["headers"][0]["headers"]
        self.csp = next(h for h in self.headers if h["key"] == "Content-Security-Policy")
        self.policy = self.csp["value"]
        self.html = self.html_path.read_text(encoding="utf-8")

    def save_config(self):
        self.config_path.write_text(json.dumps(self.config), encoding="utf-8")

    def set_policy(self, policy):
        self.csp["value"] = policy
        self.save_config()

    def set_html(self, html):
        self.html_path.write_text(html, encoding="utf-8")

    def test_baseline(self):
        self.assertEqual(verify(self.root), DIGEST)

    def test_tampered_script_body_fails_hash_check(self):
        self.set_html(self.html.replace("<script>\n", "<script>\n\n", 1))
        with self.assertRaisesRegex(AssertionError, "script-src hash"):
            verify(self.root)

    def test_required_csp_sources_are_exact_and_in_the_right_directive(self):
        hash_token = f"'sha256-{DIGEST}'"
        cases = (
            ("CDN missing everywhere", self.policy.replace(f" {CDN}", ""), "script-src"),
            ("CDN missing in script-src", self.policy.replace(f" {CDN}", "", 1), "script-src"),
            ("wildcard missing in connect-src", self.policy.replace(f" {WILDCARD}", ""), "connect-src"),
            ("CDN look-alike", self.policy.replace(CDN, f"{CDN}.evil.example", 1), "script-src"),
            (
                "wildcard look-alike",
                self.policy.replace(WILDCARD, f"{WILDCARD}.attacker.invalid"),
                "connect-src",
            ),
            (
                "hash moved to img-src",
                self.policy.replace(f" {hash_token}", "").replace("img-src ", f"img-src {hash_token} "),
                "script-src hash",
            ),
        )
        for label, policy, message in cases:
            with self.subTest(label):
                self.set_policy(policy)
                with self.assertRaisesRegex(AssertionError, message):
                    verify(self.root)

    def test_duplicate_directives_are_rejected_case_insensitively(self):
        self.set_policy("SCRIPT-SRC 'none'; " + self.policy)
        with self.assertRaisesRegex(AssertionError, "duplicate CSP directive: script-src"):
            verify(self.root)

    def test_csp_separators_must_be_ascii_whitespace(self):
        self.set_policy(self.policy.replace("script-src ", "script-src\t ", 1))
        self.assertEqual(verify(self.root), DIGEST)

        for separator in ("\u00a0", "\v"):
            with self.subTest(separator=separator):
                self.set_policy(self.policy.replace("script-src ", f"script-src{separator}", 1))
                with self.assertRaises(AssertionError):
                    verify(self.root)

    def test_csp_keyword_case_does_not_change_validation(self):
        self.set_policy(self.policy.replace("'self'", "'SELF'").replace("'none'", "'NONE'"))
        self.assertEqual(verify(self.root), DIGEST)

        self.set_policy(self.policy.replace("script-src ", "script-src 'UNSAFE-INLINE' ", 1))
        with self.assertRaisesRegex(AssertionError, "script-src 'unsafe-inline'"):
            verify(self.root)

    def test_script_src_elem_must_permit_both_scripts(self):
        hash_token = f"'sha256-{DIGEST}'"
        for sources, error in (
            ("", "script-src-elem hash"),
            (CDN, "script-src-elem hash"),
            (f"{hash_token.lower()} {CDN}", "script-src-elem hash"),
            (hash_token, "script-src-elem CookieYes CDN"),
            (f"{hash_token} {CDN} 'STRICT-DYNAMIC'", "script-src-elem 'strict-dynamic'"),
            (f"{hash_token} {CDN}", None),
        ):
            with self.subTest(sources=sources):
                self.set_policy(self.policy + f"; script-src-elem {sources}")
                if error:
                    with self.assertRaisesRegex(AssertionError, error):
                        verify(self.root)
                else:
                    self.assertEqual(verify(self.root), DIGEST)

    def test_style_and_script_directive_order_does_not_matter(self):
        segments = self.policy.split("; ")
        style = next(segment for segment in segments if segment.startswith("style-src "))
        segments.remove(style)
        self.set_policy("; ".join([style, *segments]))
        self.assertEqual(verify(self.root), DIGEST)

        for name in ("default-src", "script-src", "script-src-attr"):
            with self.subTest(name=name):
                segments_with_unsafe = [
                    f"{segment} 'unsafe-inline'" if segment.split()[0] == name else segment
                    for segment in segments
                ]
                self.set_policy("; ".join([style, *segments_with_unsafe]))
                with self.assertRaisesRegex(AssertionError, f"{name} 'unsafe-inline'"):
                    verify(self.root)

    def test_script_src_elem_rejects_unsafe_inline_before_style_src(self):
        self.set_policy(self.policy.replace("style-src ", "script-src-elem 'unsafe-inline'; style-src ", 1))
        with self.assertRaisesRegex(AssertionError, "script-src-elem 'unsafe-inline'"):
            verify(self.root)

    def test_missing_policy_fails_with_assertion(self):
        self.headers.remove(self.csp)
        self.save_config()
        with self.assertRaisesRegex(AssertionError, "script-src hash"):
            verify(self.root)

    def test_requires_exactly_one_script_without_attributes(self):
        for count, html in (
            (0, self.html.replace("<script>", '<script id="inline">', 1)),
            (2, self.html + "<script>0;</script>"),
        ):
            with self.subTest(count=count):
                self.set_html(html)
                with self.assertRaisesRegex(AssertionError, f"expected one inline script, got {count}"):
                    verify(self.root)

    def test_extra_inline_script_with_attributes_is_ignored(self):
        self.set_html(self.html + '<script id="extra">0;</script>')
        self.assertEqual(verify(self.root), DIGEST)

    def test_cookieyes_url_must_be_an_exact_script_src(self):
        external_script = next(line for line in self.html.splitlines() if SCRIPT_URL in line)
        for replacement in (f"<!-- {external_script} -->", external_script.replace(SCRIPT_URL, f"{SCRIPT_URL}.invalid")):
            with self.subTest(replacement=replacement):
                self.set_html(self.html.replace(external_script, replacement, 1))
                with self.assertRaises(AssertionError):
                    verify(self.root)

    def test_wrong_or_missing_redirect_fields(self):
        redirect = self.config["redirects"][0]
        original = redirect.copy()
        for key, wrong in (("source", "/wrong"), ("destination", "/wrong"), ("permanent", False)):
            for missing in (False, True):
                with self.subTest(key=key, missing=missing):
                    redirect.update(original)
                    if missing:
                        redirect.pop(key)
                    else:
                        redirect[key] = wrong
                    self.save_config()
                    with self.assertRaisesRegex(AssertionError, "missing legacy landing redirects:"):
                        verify(self.root)

    def test_main_deployment_must_be_explicitly_disabled(self):
        deployment = self.config["git"]["deploymentEnabled"]
        for value in (True, 0):
            with self.subTest(value=value):
                deployment["main"] = value
                self.save_config()
                with self.assertRaises(AssertionError):
                    verify(self.root)
        deployment.pop("main")
        self.save_config()
        with self.assertRaises(AssertionError):
            verify(self.root)

    def test_wrong_or_missing_checked_header(self):
        for key in (
            "X-Content-Type-Options",
            "X-Frame-Options",
            "Permissions-Policy",
            "Cross-Origin-Resource-Policy",
            "Strict-Transport-Security",
        ):
            with self.subTest(key=key):
                header = next(h for h in self.headers if h["key"] == key)
                original = header["value"]
                header["value"] = "invalid"
                self.save_config()
                with self.assertRaises(AssertionError):
                    verify(self.root)
                header["value"] = original
                self.headers.remove(header)
                self.save_config()
                with self.assertRaises(KeyError) as exc:
                    verify(self.root)
                self.assertEqual(exc.exception.args, (key,))
                self.headers.append(header)


if __name__ == "__main__":
    unittest.main()
