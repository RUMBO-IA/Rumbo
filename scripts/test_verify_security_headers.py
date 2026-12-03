import base64
import hashlib
import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock


ROOT = Path(__file__).resolve().parents[1]
VERIFIER = ROOT / "scripts" / "verify_security_headers.py"
COOKIEYES_CDN = "https://cdn-cookieyes.com"
COOKIEYES_API = "https://*.cookieyes.com"
COOKIEYES_TAG = (
    f'<script src="{COOKIEYES_CDN}/client_data/'
    '7b543bb9f5d3733c1f7e966ca7392b40/script.js"></script>'
)
BODY = '\n  const label = "café &amp; <tag>";\n'
BODY_HASH = base64.b64encode(hashlib.sha256(BODY.encode("utf-8")).digest()).decode("ascii")
HASH_SOURCE = f"'sha256-{BODY_HASH}'"
INLINE_TAG = f"<script>{BODY}</script>"


class SecurityHeadersVerifierTests(unittest.TestCase):
    def setUp(self):
        # Keep the unrelated header and redirect requirements satisfied.
        self.config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))

    def verify(self, markup=INLINE_TAG, *, script_sources=None, connection_sources=None, extra=""):
        if script_sources is None:
            script_sources = f"'self' {COOKIEYES_CDN} {HASH_SOURCE}"
        if connection_sources is None:
            connection_sources = f"'self' {COOKIEYES_CDN} {COOKIEYES_API}"
        csp = (
            f"script-src {script_sources}; script-src-attr 'none'; ; "
            f"style-src 'self' 'unsafe-inline'; connect-src {connection_sources}; "
            "object-src 'none'; frame-ancestors 'none'; frame-src 'none'; "
            "base-uri 'none'; form-action 'self'; upgrade-insecure-requests; "
            f"{extra}"
        )
        for header in self.config["headers"][0]["headers"]:
            if header["key"] == "Content-Security-Policy":
                header["value"] = csp
                break
        else:
            self.fail("vercel.json has no Content-Security-Policy header")

        documents = {
            ROOT / "vercel.json": json.dumps(self.config),
            ROOT / "index.html": COOKIEYES_TAG + markup,
        }
        output = io.StringIO()
        with mock.patch.object(
            Path, "read_text", autospec=True, side_effect=lambda path, **_: documents[path]
        ), redirect_stdout(output):
            runpy.run_path(str(VERIFIER), run_name="__main__")
        return output.getvalue().strip()

    def test_hashes_raw_script_body_and_ignores_ineligible_elements(self):
        markup = (
            "<!-- <script>ignored comment</script> -->"
            '<script type="application/json">{"ignored": true}</script>'
            f"<ScRiPt >{BODY}</sCrIpT>"
        )
        self.assertEqual(self.verify(markup), f"SECURITY_HEADERS_PASS {BODY_HASH}")

    def test_rejects_missing_or_multiple_eligible_scripts(self):
        for markup, count in (("", 0), (INLINE_TAG * 2, 2)):
            with self.subTest(count=count):
                with self.assertRaisesRegex(AssertionError, f"expected one inline script, got {count}"):
                    self.verify(markup)

    def test_does_not_count_an_unterminated_script_even_with_a_matching_body(self):
        with self.assertRaisesRegex(AssertionError, "^expected one inline script, got 0$"):
            self.verify(f"<script>{BODY}")

    def test_rejects_self_closing_script_tags(self):
        for tag in ("<script/>", '<SCRIPT src="/local.js" />'):
            with self.subTest(tag=tag):
                with self.assertRaisesRegex(SystemExit, "^self-closing script tag is not allowed$"):
                    self.verify(tag + INLINE_TAG)

    def test_accepts_self_closing_void_elements_alongside_a_valid_script(self):
        markup = '<meta charset="utf-8" />' + INLINE_TAG
        self.assertEqual(self.verify(markup), f"SECURITY_HEADERS_PASS {BODY_HASH}")

    def test_rejects_hash_after_script_whitespace_changes(self):
        with self.assertRaises(AssertionError):
            self.verify(f"<script>{BODY} </script>")

    def test_requires_the_exact_hash_token_in_script_src(self):
        for sources, extra in (
            (f"'self' {COOKIEYES_CDN}", f"style-src-elem 'self' {HASH_SOURCE}"),
            (f"'self' {COOKIEYES_CDN} {HASH_SOURCE}suffix", ""),
        ):
            with self.subTest(sources=sources, extra=extra):
                with self.assertRaises(AssertionError):
                    self.verify(script_sources=sources, extra=extra)

    def test_rejects_duplicate_directives_including_mixed_case_and_empty_values(self):
        for duplicate, name in (
            ("script-src 'self'", "script-src"),
            ("CoNnEcT-SrC 'self'", "connect-src"),
            ("UPGRADE-INSECURE-REQUESTS", "upgrade-insecure-requests"),
        ):
            with self.subTest(duplicate=duplicate):
                with self.assertRaisesRegex(SystemExit, f"^duplicate CSP directive: {name}$"):
                    self.verify(extra=duplicate)

    def test_accepts_cookieyes_allowed_by_the_script_element_override(self):
        self.assertEqual(
            self.verify(
                script_sources=f"'self' {HASH_SOURCE}",
                extra=f"SCRIPT-SRC-ELEM\t'self'  {COOKIEYES_CDN}\t{HASH_SOURCE}",
            ),
            f"SECURITY_HEADERS_PASS {BODY_HASH}",
        )

    def test_requires_cookieyes_in_the_effective_script_element_sources(self):
        for sources, extra in (
            (f"'self' {HASH_SOURCE} {COOKIEYES_CDN}.example.test", ""),
            (f"'self' {HASH_SOURCE} {COOKIEYES_CDN}", f"script-src-elem 'self' {HASH_SOURCE}"),
            (f"'self' {HASH_SOURCE} {COOKIEYES_CDN}", "script-src-elem"),
        ):
            with self.subTest(sources=sources, extra=extra):
                with self.assertRaisesRegex(AssertionError, "^missing CookieYes script source$"):
                    self.verify(script_sources=sources, extra=extra)

    def test_requires_both_exact_cookieyes_connection_sources_in_connect_src(self):
        for required, remaining in ((COOKIEYES_CDN, COOKIEYES_API), (COOKIEYES_API, COOKIEYES_CDN)):
            with self.subTest(required=required):
                with self.assertRaisesRegex(AssertionError, "^missing CookieYes connection sources$"):
                    self.verify(
                        connection_sources=f"'self' {remaining} {required}.example.test",
                        extra=f"img-src 'self' {required}",
                    )


if __name__ == "__main__":
    unittest.main()
