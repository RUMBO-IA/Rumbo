import unittest
from pathlib import Path

from scripts import verify_brand_contract as brand

ROOT = Path(__file__).resolve().parents[1]

PUBLISHER_SURFACES = {
    "support": ("openai-support.html", "<h2>rumbo ia support</h2>"),
    "privacy": ("openai-privacy.html", "<title>privacy — rumbo ia</title>"),
    "terms": ("openai-terms.html", "<title>terms — rumbo ia</title>"),
}


class PublisherSupportPageTests(unittest.TestCase):
    def test_publisher_surface_map_matches_verifier_contract(self):
        expected = {brand.OPENAI_SUPPORT, *brand.OPENAI_LEGAL}
        covered = {Path(filename) for filename, _ in PUBLISHER_SURFACES.values()}
        self.assertEqual({rel.as_posix() for rel in expected}, {rel.as_posix() for rel in covered})
        self.assertNotIn(brand.OPENAI_SUPPORT.name, brand.HUMAN_CONTROL_EXEMPT_NAMES)
        for rel in brand.OPENAI_LEGAL:
            self.assertIn(rel.name, brand.HUMAN_CONTROL_EXEMPT_NAMES)

    def test_openai_support_is_dedicated_support_surface(self):
        raw_support = (ROOT / "openai-support.html").read_text(encoding="utf-8-sig")
        html = raw_support.lower()
        self.assertIn("<title>rumbo ia | operational ai systems support</title>", html)
        self.assertIn("support for <em>bounded, human-controlled operational ai.</em>", html)
        for pillar in ("revenue recovery", "agent reliability", "guardian"):
            with self.subTest(pillar=pillar):
                self.assertIn(f"<h3>{pillar}</h3>", html)
        self.assertIn('href="mailto:sebastian@rumbo.verso.fans"', html)
        self.assertIn('href="/privacy"', html)
        self.assertIn('href="/terms"', html)
        self.assertIn("do not include passwords", html)
        self.assertIsNotNone(brand.HUMAN_CONTROL.search(raw_support))
        # verify() requires these substrings. HUMAN_CONTROL also matches
        # "human-controlled", so it does not replace the "human control" pin.
        for phrase in (
            "operational ai systems",
            "revenue recovery",
            "agent reliability",
            "guardian",
            "human control",
        ):
            with self.subTest(required=phrase):
                self.assertIn(phrase, html)
        # Match production verifier: HTML block/metadata scan, not whole-document normalize.
        legacy_errors: list[str] = []
        brand._check_legacy_positioning(brand.OPENAI_SUPPORT, raw_support, legacy_errors)
        self.assertEqual([], legacy_errors)

    def test_publisher_surfaces_follow_canonical_brand_hierarchy(self):
        registry = brand.load_registry(ROOT)
        for name, (filename, publisher_label) in PUBLISHER_SURFACES.items():
            with self.subTest(surface=name):
                raw = (ROOT / filename).read_text(encoding="utf-8-sig")
                html = raw.lower()
                self.assertIn(publisher_label, html)
                self.assertIn("rumbo ia", html)
                normalized = brand._normalize(raw)
                for claim in brand.FORBIDDEN_PUBLIC_CLAIMS:
                    with self.subTest(surface=name, claim=claim):
                        self.assertNotIn(brand._normalize(claim), normalized)
                legacy_errors: list[str] = []
                brand._check_legacy_positioning(Path(filename), raw, legacy_errors)
                self.assertEqual([], legacy_errors, filename)
                for denied in ("Rumbo IA CRM", "Rumbo Avanza", *registry["non_canonical"], *brand.FORBIDDEN_ALIASES):
                    with self.subTest(surface=name, denied=denied):
                        self.assertFalse(
                            brand._contains_alias(raw, denied),
                            f"{filename} contains non-canonical brand token {denied!r}",
                        )

    def test_publisher_pages_reject_encoded_aliases_and_injected_claims(self):
        injections = (
            ("Rumbo&nbsp;AI", "Rumbo AI"),
            ("Rumbo&#32;AI", "Rumbo AI"),
            ("RUMBO&#46;AI", "RUMBO.AI"),
            ("Avan&#122;a", "Avanza"),
            ("Rumbo&#32;IA&#32;CRM", "Rumbo IA CRM"),
            ("Rumbo&nbsp;Avanza", "Rumbo Avanza"),
        )
        for filename, _label in PUBLISHER_SURFACES.values():
            raw = (ROOT / filename).read_text(encoding="utf-8-sig")
            for injected, alias in injections:
                with self.subTest(surface=filename, alias=alias):
                    self.assertTrue(brand._contains_alias(raw + "<p>" + injected + "</p>", alias))
                    self.assertFalse(brand._contains_alias(raw, alias))
            poisoned_claim = raw + "<p>fully autonomous</p>"
            self.assertIn(
                brand._normalize("fully autonomous"),
                brand._normalize(poisoned_claim),
            )
            legacy_errors: list[str] = []
            brand._check_legacy_positioning(
                Path(filename),
                raw + "<p>Unified CRM</p>",
                legacy_errors,
            )
            self.assertTrue(any("unified crm" in error for error in legacy_errors), filename)

    def test_suite_is_wired_to_brand_gate_without_editing_privacy_pin(self):
        brand_gate = (ROOT / ".github/workflows/brand-gate.yml").read_text(encoding="utf-8")
        self.assertIn("python -m unittest scripts.test_openai_support_semantics -v", brand_gate)
        for surface in ("openai-support.html", "openai-privacy.html", "openai-terms.html"):
            self.assertIn(f'"{surface}"', brand_gate)
        privacy = (ROOT / ".github/workflows/privacy-gate.yml").read_text(encoding="utf-8")
        self.assertNotIn("test_openai_support_semantics", privacy)


if __name__ == "__main__":
    unittest.main()
