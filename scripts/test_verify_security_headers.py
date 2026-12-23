import base64
import hashlib
import io
import json
import runpy
import shutil
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
COOKIEYES_CDN = "https://cdn-cookieyes.com"
COOKIEYES_WILDCARD = "https://*.cookieyes.com"
COOKIEYES_TAG = (
    f'<script src="{COOKIEYES_CDN}/client_data/'
    '7b543bb9f5d3733c1f7e966ca7392b40/script.js"></script>'
)
SCRIPT_BODY = '\nconst label = "café &amp; &#65; <tag>";\n'
SCRIPT_HASH = base64.b64encode(hashlib.sha256(SCRIPT_BODY.encode("utf-8")).digest()).decode()
HASH_SOURCE = f"'sha256-{SCRIPT_HASH}'"
INLINE_SCRIPT = f"<script>{SCRIPT_BODY}</script>"


class SecurityHeadersTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.verifier = self.root / "scripts" / "verify_security_headers.py"
        self.verifier.parent.mkdir()
        shutil.copyfile(ROOT / "scripts" / self.verifier.name, self.verifier)
        self.config = json.loads((ROOT / "vercel.json").read_text(encoding="utf-8"))
        self.csp_header = next(
            header for header in self.config["headers"][0]["headers"]
            if header["key"] == "Content-Security-Policy"
        )

    def verify(self, markup=INLINE_SCRIPT, *, csp=None):
        if csp is None:
            csp = self.policy()
        self.csp_header["value"] = csp
        (self.root / "vercel.json").write_text(json.dumps(self.config), encoding="utf-8")
        (self.root / "index.html").write_text(COOKIEYES_TAG + markup, encoding="utf-8")
        with redirect_stdout(io.StringIO()) as output:
            runpy.run_path(str(self.verifier), run_name="__main__")
        return output.getvalue()

    @staticmethod
    def policy(*, script_hash=HASH_SOURCE, cdn=COOKIEYES_CDN,
               wildcard=COOKIEYES_WILDCARD):
        # The verifier requires the CookieYes CDN origin in script-src and
        # both CookieYes origins in connect-src, alongside the inline hash.
        return (
            f"script-src 'self' {script_hash} {cdn}; script-src-attr 'none';"
            f" ;; \n\t img-src 'self'\t{cdn}  ; style-src 'self' 'unsafe-inline';"
            f" connect-src 'self'\t{cdn} {wildcard};"
            " object-src 'none'; frame-ancestors 'none'; frame-src 'none';"
            " base-uri 'none'; form-action 'self'; upgrade-insecure-requests;"
        )

    def test_hashes_raw_script_body_and_accepts_sources_in_separate_directives(self):
        self.assertEqual(self.verify(), f"SECURITY_HEADERS_PASS {SCRIPT_HASH}\n")

    def test_ignores_scripts_in_comments_and_scripts_with_attributes(self):
        markup = (
            "<!-- <script>ignored comment</script> -->"
            "<script defer>ignored attributed script</script>"
            + INLINE_SCRIPT
            + '<script type="application/json">{"ignored": true}</script>'
        )
        self.assertEqual(self.verify(markup), f"SECURITY_HEADERS_PASS {SCRIPT_HASH}\n")

    def test_recognizes_attribute_free_script_tags_with_mixed_case_and_spacing(self):
        markup = f"<ScRiPt \t>{SCRIPT_BODY}</sCrIpT>"
        self.assertEqual(self.verify(markup), f"SECURITY_HEADERS_PASS {SCRIPT_HASH}\n")

    def test_requires_one_complete_attribute_free_inline_script(self):
        for markup, count in (
            ("", 0),
            (f"<script>{SCRIPT_BODY}", 0),
            (INLINE_SCRIPT + "<script></script>", 2),
        ):
            with self.subTest(markup=markup):
                with self.assertRaisesRegex(AssertionError, f"expected one inline script, got {count}$"):
                    self.verify(markup)

    def test_rejects_stale_hash_after_script_body_changes(self):
        with self.assertRaises(AssertionError):
            self.verify(f"<script>{SCRIPT_BODY} </script>")

    def test_rejects_correct_hash_when_present_only_in_another_directive(self):
        csp = self.policy(script_hash="") + f" default-src 'self' {HASH_SOURCE};"
        with self.assertRaises(AssertionError):
            self.verify(csp=csp)

    def test_requires_complete_hash_source_token(self):
        with self.assertRaises(AssertionError):
            self.verify(csp=self.policy(script_hash=f"{HASH_SOURCE}extra"))

    def test_requires_each_cookieyes_origin_as_a_standalone_source(self):
        for key, origin in (("cdn", COOKIEYES_CDN), ("wildcard", COOKIEYES_WILDCARD)):
            for replacement in ("", f"{origin}.example", f"{origin}/asset"):
                with self.subTest(source=key, replacement=replacement):
                    csp = self.policy(**{key: replacement})
                    with self.assertRaises(AssertionError):
                        self.verify(csp=csp)


if __name__ == "__main__":
    unittest.main()
