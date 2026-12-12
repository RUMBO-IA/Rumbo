import re
import unittest
from collections.abc import Iterator
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

from scripts import verify_commercial_coherence as verifier

ROOT = Path(__file__).resolve().parents[1]


@dataclass
class PageElement:
    tag: str
    attrs: dict[str, str | None] = field(default_factory=dict)
    children: list["PageElement"] = field(default_factory=list)
    text_parts: list[str] = field(default_factory=list)

    @property
    def text(self) -> str:
        return " ".join("".join(self.text_parts).split())

    def find(self, tag: str, **attrs: str) -> Iterator["PageElement"]:
        for child in self.children:
            if child.tag == tag and all(child.attrs.get(key) == value for key, value in attrs.items()):
                yield child
            yield from child.find(tag, **attrs)


class HomepageParser(HTMLParser):
    # Track landmarks and the content needed by the tests, ignoring layout wrappers.
    tags = {"nav", "section", "article", "h2", "h3", "p", "a"}

    def __init__(self, html: str):
        super().__init__()
        self.root = PageElement("document")
        self.stack = [self.root]
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag in self.tags:
            element = PageElement(tag, dict(attrs))
            self.stack[-1].children.append(element)
            self.stack.append(element)

    def handle_endtag(self, tag):
        if self.stack[-1].tag == tag:
            self.stack.pop()

    def handle_data(self, data):
        self.stack[-1].text_parts.append(data)


class HomepagePortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.source = (ROOT / "index.html").read_bytes()
        cls.html = cls.source.decode("utf-8")
        cls.page = HomepageParser(cls.html).root

    def portfolio(self):
        sections = list(self.page.find("section", id="portfolio"))
        self.assertEqual(len(sections), 1, "The Portfolio fragment must identify one section")
        return sections[0]

    def test_homepage_starts_with_doctype_without_bom(self):
        self.assertTrue(self.source.lower().startswith(b"<!doctype html>"))

    def test_navigation_link_points_to_portfolio_heading(self):
        links = [link for nav in self.page.find("nav") for link in nav.find("a", href="#portfolio")]
        self.assertEqual([link.text for link in links], ["Portfolio"])
        self.assertTrue(any("RUMBO" in heading.text for heading in self.portfolio().find("h2")))

    def test_mobile_nav_keeps_portfolio_and_pilot_links_visible(self):
        mobile = re.search(
            r"@media\s*\(\s*max-width\s*:\s*680px\s*\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}",
            self.html,
        )
        self.assertIsNotNone(mobile, "Missing mobile layout at 680px")
        hide_rule = re.search(
            r"\.navlinks\s+a((?::not\(\.[\w-]+\))*)\s*\{\s*display\s*:\s*none\s*;?\s*\}",
            mobile[1],
        )
        self.assertIsNotNone(hide_rule, "Missing the rule that hides secondary mobile nav links")
        exemptions = set(re.findall(r":not\(\.([\w-]+)\)", hide_rule[1]))
        links = {link.attrs["href"]: link for nav in self.page.find("nav") for link in nav.find("a")}
        for href, expected_visible in (
            ("#portfolio", True), ("#contacto", True), ("#producto", False),
        ):
            with self.subTest(href=href):
                classes = links[href].attrs.get("class", "").split()
                self.assertEqual(not exemptions.isdisjoint(classes), expected_visible)

    def test_portfolio_copy_preserves_spanish_accents_and_scope_limits(self):
        portfolio = self.portfolio()
        self.assertIn("Portfolio público", portfolio.text)
        intro = next(portfolio.find("p")).text
        self.assertIn("La operación comercial sigue siendo el foco principal", intro)
        self.assertIn("superficies públicas", intro)
        self.assertIn("alcance explícito", intro)
        self.assertIn("no implican aprobación de terceros, publicación en marketplaces ni producción global", intro)

    def test_offerings_have_distinct_links_and_only_external_links_open_new_tabs(self):
        destinations = {
            "CRM + Revenue Recovery": "#demo",
            "RUMBO Guardian": "https://github.com/RUMBO-IA/rumbo-guardian",
            "RUMBO Agent Reliability": "https://sebastian-ai-workflow-reliability.miniup.app/",
        }
        cards = list(self.portfolio().find("article"))
        self.assertCountEqual(
            [heading.text for card in cards for heading in card.find("h3")],
            destinations,
        )
        for card in cards:
            headings = list(card.find("h3"))
            self.assertEqual(len(headings), 1)
            offering = headings[0].text
            with self.subTest(offering=offering):
                links = list(card.find("a"))
                self.assertEqual(len(links), 1)
                link = links[0]
                self.assertTrue(link.text, "The call to action must have a visible label")
                destination = destinations[offering]
                self.assertEqual(link.attrs.get("href"), destination)
                if destination == "#demo":
                    self.assertEqual(len(list(self.page.find("section", id="demo"))), 1)
                    self.assertIn(link.attrs.get("target"), (None, "_self"))
                    continue
                self.assertEqual(link.attrs.get("target"), "_blank")
                self.assertLessEqual({"noopener", "noreferrer"}, set(link.attrs.get("rel", "").split()))


class CommercialCoherenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")

    def test_current_public_surface_passes(self):
        self.assertEqual(verifier.check(self.readme, self.html), [])

    def test_monthly_pricing_is_rejected(self):
        errors = verifier.check(self.readme, self.html + "\n<div>USD 149/mes</div>")
        self.assertIn("MONTHLY_PRICE", errors)

    def test_any_public_mailto_is_rejected(self):
        errors = verifier.check(
            self.readme,
            self.html + '\n<a href="mailto:' + "test" + "@" + 'example.com">Contacto</a>',
        )
        self.assertIn("PUBLIC_MAILTO", errors)

    def test_noncanonical_typeform_is_rejected(self):
        changed = self.html.replace(
            verifier.TYPEFORM,
            "https://form.typeform.com/to/WRONG123",
        )
        errors = verifier.check(self.readme, changed)
        self.assertIn("NONCANONICAL_TYPEFORM", errors)
        self.assertIn("CANONICAL_TYPEFORM_ANCHOR_MISSING", errors)

    def test_internal_contact_cta_is_required(self):
        changed = self.html.replace('href="#contacto"', 'href="#producto"', 1)
        errors = verifier.check(self.readme, changed)
        self.assertIn("CONTACT_CTA_MISSING", errors)


if __name__ == "__main__":
    unittest.main()
