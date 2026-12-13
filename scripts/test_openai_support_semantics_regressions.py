import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import test_openai_support_semantics as semantics


PUBLISHER_PAGES = {
    "support": """<html lang="en">
    <head><title>RUMBO OpenAI Support</title></head>
    <body>
    <h1>Support for RUMBO apps and plugins</h1>
    <p>Agent Reliability, Guardian, and RUMBO CRM</p>
    <p>Do not send passwords.</p>
    <a href="mailto:sebastian@rumbo.verso.fans">Contact support</a>
    <a href="/openai-privacy">Privacy</a>
    <a href="/openai-terms">Terms</a>
    </body></html>""",
    "privacy": "<h1>RUMBO IA Privacy</h1><p>RUMBO CRM — privacy notice.</p>",
    "terms": "<h1>RUMBO IA Terms</h1><p>RUMBO CRM — terms of use.</p>",
}


class PublisherSupportSemanticsRegressionTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.enterContext(patch.object(semantics, "ROOT", self.root))
        self.support_check = semantics.PublisherSupportPageTests(
            "test_openai_support_is_dedicated_support_surface"
        ).debug
        self.brand_check = semantics.PublisherSupportPageTests(
            "test_publisher_surfaces_follow_canonical_brand_hierarchy"
        ).debug

    def write_pages(self, **overrides):
        for surface, html in (PUBLISHER_PAGES | overrides).items():
            (self.root / f"openai-{surface}.html").write_text(
                html, encoding="utf-8-sig"
            )

    def test_write_pages_resets_previous_overrides(self):
        self.write_pages(support="first support", privacy="first privacy")
        self.write_pages(terms="second terms")

        for surface, expected in (
            ("support", PUBLISHER_PAGES["support"]),
            ("privacy", PUBLISHER_PAGES["privacy"]),
            ("terms", "second terms"),
        ):
            with self.subTest(surface=surface):
                self.assertEqual(
                    (self.root / f"openai-{surface}.html").read_text(encoding="utf-8-sig"),
                    expected,
                )

    def test_fixture_cleanup_restores_root_even_when_a_check_fails(self):
        real_temporary_directory = tempfile.TemporaryDirectory
        for should_fail in (False, True):
            with self.subTest(should_fail=should_fail):
                directories = []

                def make_directory():
                    directory = real_temporary_directory()
                    directories.append(Path(directory.name))
                    return directory

                overrides = {"support": "<p>Missing required content</p>"} if should_fail else {}
                nested = type(self)("test_checks_accept_mixed_case_publisher_pages")
                result = unittest.TestResult()
                with patch.object(tempfile, "TemporaryDirectory", side_effect=make_directory):
                    with patch.dict(PUBLISHER_PAGES, overrides):
                        nested.run(result)

                self.assertEqual(result.testsRun, 1)
                self.assertEqual(len(result.errors), 0)
                self.assertEqual(len(result.failures), int(should_fail))
                self.assertEqual(len(directories), 1)
                self.assertFalse(directories[0].exists())
                self.assertEqual(semantics.ROOT, self.root)

    def test_checks_accept_mixed_case_publisher_pages(self):
        self.write_pages()
        self.support_check()
        self.brand_check()

    def test_support_check_rejects_incomplete_support_page(self):
        for expected, replacement in (
            ("RUMBO OpenAI Support", "Corporate Support"),
            ("Support for RUMBO apps and plugins", "Contact our team"),
            ("Agent Reliability", "Product A"),
            ("Guardian", "Product B"),
            ("RUMBO CRM", "Product C"),
            # Use an address allowed by the privacy gate but invalid for publisher support.
            ("mailto:sebastian@rumbo.verso.fans", "mailto:noreply@github.com"),
            ("/openai-privacy", "/privacy"),
            ("/openai-terms", "/terms"),
            ("Do not send passwords", "Describe what happened"),
        ):
            with self.subTest(missing=expected):
                self.write_pages(
                    support=PUBLISHER_PAGES["support"].replace(expected, replacement)
                )
                with self.assertRaisesRegex(AssertionError, "not found"):
                    self.support_check()

    def test_support_check_rejects_legacy_pitch_even_with_support_content(self):
        self.write_pages(support=PUBLISHER_PAGES["support"].replace(
            "</body>", "<p>Turn customer conversations into opportunities.</p></body>"
        ))
        with self.assertRaisesRegex(AssertionError, "unexpectedly found"):
            self.support_check()

    def test_brand_check_rejects_legacy_names_on_each_page(self):
        for surface, html in PUBLISHER_PAGES.items():
            for name in ("RUMBO IA CRM", "Avanza"):
                with self.subTest(surface=surface, name=name):
                    self.write_pages(**{
                        surface: html.replace("RUMBO CRM", f"RUMBO CRM ({name})")
                    })
                    with self.assertRaisesRegex(AssertionError, "unexpectedly found"):
                        self.brand_check()

    def test_brand_check_requires_each_page_to_name_the_product(self):
        for surface, html in PUBLISHER_PAGES.items():
            with self.subTest(surface=surface):
                self.write_pages(**{surface: html.replace("RUMBO CRM", "the product")})
                with self.assertRaisesRegex(AssertionError, "not found"):
                    self.brand_check()

    def test_brand_check_requires_company_name_on_each_legal_page(self):
        for surface in ("privacy", "terms"):
            with self.subTest(surface=surface):
                self.write_pages(**{
                    surface: PUBLISHER_PAGES[surface].replace("RUMBO IA", "the company")
                })
                with self.assertRaisesRegex(AssertionError, "not found"):
                    self.brand_check()
