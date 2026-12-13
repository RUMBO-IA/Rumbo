import re
import unittest
from html.parser import HTMLParser
from pathlib import Path
from unicodedata import normalize
from xml.etree.ElementTree import TreeBuilder

from scripts import verify_commercial_coherence as verifier

ROOT = Path(__file__).resolve().parents[1]


class HomepageParser(HTMLParser):
    """Build a queryable tree for the explicitly nested homepage markup."""

    VOID_TAGS = frozenset(
        "area base br col embed hr img input link meta param source track wbr".split()
    )

    def __init__(self, html):
        super().__init__()
        self.tree = TreeBuilder()
        self.feed(html)
        self.close()
        self.document = self.tree.close()

    def handle_starttag(self, tag, attrs):
        self.tree.start(tag, dict(attrs))
        if tag in self.VOID_TAGS:
            self.tree.end(tag)

    def handle_endtag(self, tag):
        self.tree.end(tag)

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if tag not in self.VOID_TAGS:
            self.handle_endtag(tag)

    def handle_data(self, data):
        self.tree.data(data)


class HomepagePortfolioTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        html = (ROOT / "index.html").read_text(encoding="utf-8")
        cls.page = HomepageParser(html).document

    def fragment_target(self, href):
        self.assertTrue(href.startswith("#"), href)
        targets = self.page.findall(f".//*[@id='{href[1:]}']")
        self.assertEqual(len(targets), 1, f"{href} must resolve exactly once")
        return targets[0]

    def portfolio_nav_link(self):
        links = [
            link
            for group in self.page.findall(".//nav//div")
            if "navlinks" in group.get("class", "").split()
            for link in group.findall(".//a[@href='#portfolio']")
        ]
        self.assertEqual(len(links), 1, "Expected one homepage Portfolio nav link")
        return links[0]

    @staticmethod
    def visible_text(element):
        return normalize("NFC", " ".join("".join(element.itertext()).split()))

    def test_portfolio_navigation_exposes_products_and_preserves_existing_anchor(self):
        link = self.portfolio_nav_link()
        self.assertEqual(self.visible_text(link), "Portfolio")
        portfolio = self.fragment_target(link.get("href"))
        self.assertIs(portfolio.find(".//*[@id='productos']"), self.fragment_target("#productos"))
        self.assertIsNotNone(self.page.find(".//header//a[@href='#productos']"))

    def test_mobile_nav_hide_rule_exempts_portfolio_and_contact_cta(self):
        # Check the stylesheet contract without a browser or a fixed breakpoint.
        styles = "\n".join(style.text or "" for style in self.page.findall(".//style"))
        rules = re.findall(
            r"@media\s*\(\s*max-width\s*:[^)]+\)\s*\{((?:[^{}]+\{[^{}]*\}\s*)+)",
            styles,
        )
        hide_rules = [
            selector.strip()
            for block in rules
            for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", block)
            if re.search(r"(?:^|;)\s*display\s*:\s*none\s*(?:;|$)", declarations)
            for selector in selectors.split(",")
            if selector.strip().startswith(".navlinks a")
        ]
        self.assertTrue(hide_rules, "Expected a narrow viewport nav link hide rule")
        portfolio_classes = self.portfolio_nav_link().get("class", "").split()
        contact = self.page.find(".//nav//a[@href='#contacto']")
        self.assertIsNotNone(contact)
        for selector in hide_rules:
            with self.subTest(selector=selector):
                exceptions = set(re.findall(r":not\(\s*\.([\w-]+)\s*\)", selector))
                self.assertTrue(exceptions.intersection(portfolio_classes), "Portfolio would be hidden")
                self.assertTrue(
                    exceptions.intersection(contact.get("class", "").split()),
                    "Contact CTA would be hidden",
                )

    def portfolio_cards(self):
        cards = {}
        for card in self.fragment_target("#portfolio").findall(".//article"):
            heading = card.find("h3")
            self.assertIsNotNone(heading, "Portfolio cards need a heading")
            name = self.visible_text(heading)
            self.assertNotIn(name, cards, "Duplicate portfolio card heading")
            cards[name] = card
        return cards

    def test_portfolio_cards_link_to_their_respective_resources(self):
        expected = {
            "Revenue Recovery": "#demo",
            "Agent Reliability": "https://sebastian-ai-workflow-reliability.miniup.app/",
            "Guardian": "https://github.com/RUMBO-IA/rumbo-guardian",
        }
        cards = self.portfolio_cards()
        self.assertEqual(cards.keys(), expected.keys())
        for name, href in expected.items():
            with self.subTest(card=name):
                links = cards[name].findall(f".//a[@href='{href}']")
                self.assertEqual(len(links), 1, f"{name} should link once to {href}")
                link = links[0]
                self.assertTrue(self.visible_text(link), "Resource link needs visible text")
                if href.startswith("#"):
                    self.assertIn("datos simulados", self.visible_text(self.fragment_target(href)))
                else:
                    self.assertEqual(link.get("target"), "_blank")
                    self.assertLessEqual({"noopener", "noreferrer"}, set(link.get("rel", "").split()))

    def test_revenue_recovery_places_crm_in_supervised_commercial_work(self):
        card = self.portfolio_cards()["Revenue Recovery"]
        paragraph = card.find("p")
        self.assertIsNotNone(paragraph)
        description = self.visible_text(paragraph).casefold()
        for term in ("crm", "seguimientos", "supervisados"):
            with self.subTest(term=term):
                self.assertIn(term, description)

    def test_portfolio_copy_limits_claims_and_retains_spanish_accents(self):
        section_head = self.fragment_target("#portfolio").find(".//div[@class='section-head']")
        self.assertIsNotNone(section_head)
        copy = self.visible_text(section_head).casefold()
        self.assertIn("propuesta pública", copy)
        self.assertIn("operación comercial", copy)
        self.assertRegex(
            copy, r"no implican aprobación de terceros[^.]*marketplaces[^.]*producción global",
        )
        self.assertNotRegex(copy, r"\w[?\ufffd]\w", "Spanish text contains corrupted characters")


class CommercialCoherenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.readme = (ROOT / "README.md").read_text(encoding="utf-8")
        cls.html = (ROOT / "index.html").read_text(encoding="utf-8")

    def test_current_public_surface_passes(self):
        self.assertEqual(verifier.check(self.readme, self.html), [])

    def test_commercial_entrypoints_are_ready(self):
        login = (ROOT / "login.html").read_text(encoding="utf-8")
        terms = (ROOT / "terms.html").read_text(encoding="utf-8")
        refund = (ROOT / "refund.html").read_text(encoding="utf-8")
        self.assertEqual(
            verifier.check_commercial_entrypoints(self.html, login, terms, refund),
            [],
        )

    def test_unverified_google_login_is_rejected(self):
        errors = verifier.check_commercial_entrypoints(
            self.html,
            '<button id="google-button">Continue with Google</button>',
            '<a href="/refund">Refunds</a>',
            '<h1>Refund Policy</h1>',
        )
        self.assertIn("UNVERIFIED_GOOGLE_LOGIN_VISIBLE", errors)

    def test_refund_policy_must_be_linked(self):
        errors = verifier.check_commercial_entrypoints(
            self.html.replace('<a href="/refund">Refunds</a>', ''),
            '<p>Email login only. Sign in with ChatGPT is not shown until RUMBO has verified commercial SIWC approval and credentials.</p>',
            '<p>No refund link here.</p>',
            '<h1>Refund Policy</h1><p>sebastian@rumbo.verso.fans</p>',
        )
        self.assertIn("REFUND_LINK_MISSING", errors)

    def test_portal_plan_comes_from_subscription_ledger(self):
        portal = (ROOT / "portal.js").read_text(encoding="utf-8")
        self.assertNotIn("workspace.plan_id", portal)
        self.assertNotIn("workspaces?select=id,name,slug,plan_id", portal)
        self.assertIn("subscriptions?select=plan_id,status,current_period_start,current_period_end", portal)
        self.assertIn("No active subscription", portal)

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
