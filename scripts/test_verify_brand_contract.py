import json
import pathlib
import tempfile
import unittest

from scripts import verify_brand_contract as brand
from scripts.test_pr367_retired_routes import RetiredLandingRoutesTest
from scripts.test_pr367_legacy_positioning import LegacyPublicPositioningTest

BASE_STYLE = ":root{--bg:#171918;--panel:#1f2220;--panel2:#252927;--line:#343835;--text:#F2EFE7;--muted:#A9AAA4;--orange:#E66A2C;--green:#8AB7A2;--blue:#54788A;--red:#C76868}"
BASE_INDEX = f"<title>RUMBO IA</title><style>{BASE_STYLE}</style><p>IA con control humano</p><span>DATOS SIMULADOS</span>"
BASE_README = "# RUMBO IA — Operational AI Systems\nHuman-controlled Operational AI Systems: Revenue Recovery, Agent Reliability and Guardian. main is not production. Production: rumbo.verso.fans application 34c625c65e047fdec06a5bef7064d2de6bed48ba deployment dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK."
SECONDARY = "<title>RUMBO IA</title><p>Human-controlled AI workspace.</p>"
SECONDARY_README = "# RUMBO IA secondary landing\nHuman-controlled candidate surface. Production promotion requires a publication receipt."
LEGAL = "<title>RUMBO IA</title><p>Legal information for RUMBO IA.</p>"
TRUST_DOC = "<title>RUMBO IA Trust</title><p>Operational trust information for RUMBO IA with human control.</p>"
SUPPORT = "<title>RUMBO IA | Operational AI Systems Support</title><p>Operational AI Systems with human control.</p><p>Revenue Recovery · Agent Reliability · Guardian</p>"
REGISTRY = {
    "schema_version": 1,
    "roles": ["PARENT_BRAND","PUBLIC_EXPRESSION","PRODUCT","OFFER","PROFILE","TECH_NAMESPACE","SHORT_FORM"],
    "identities": {
        "RUMBO": ["PARENT_BRAND","SHORT_FORM"],
        "RUMBO IA": ["PUBLIC_EXPRESSION"],
        "RUMBO-IA": ["TECH_NAMESPACE"],
        "RUMBO Agent Reliability": ["PRODUCT"],
        "RUMBO Guardian": ["PRODUCT"],
        "Revenue Recovery Sprint": ["OFFER"],
    },
    "non_canonical": ["Avanza", "RUMBO Labs"],
    "invariants": ["KNOWN_NAME != ALLOWED_ROLE","UNKNOWN_NAME != NEW_BRAND_AUTHORITY","NON_CANONICAL_NAME = SAFE_STOP"],
}
PRODUCTION_LOCK = {
    "schema_version": 1,
    "registry_issue": "RUMBO-IA/Rumbo#72",
    "owner_authorization_comment_id": 5630078910,
    "application_sha": "34c625c65e047fdec06a5bef7064d2de6bed48ba",
    "deployment_id": "dpl_8KbqvsKuua22xK4EQYZmtF3KXmNK",
    "source_branch": "fix/test-production-release",
    "pre_transaction_deployment_id": "dpl_Previous123",
    "pre_transaction_application_sha": "44c625c65e047fdec06a5bef7064d2de6bed48ba",
    "domain": "rumbo.verso.fans",
    "status": "AUTHORIZED",
    "transaction_state": "PROMOTION_PREPARED",
    "invariant": "MAIN_ADVANCE != PRODUCTION_AUTHORITY",
}

DISTRIBUTION_LOCK = {
    "schema_version": 1, "registry_issue": "RUMBO-IA/Rumbo#72", "observed_at": "2026-09-11",
    "overall_status": "PARTIAL_PASS", "required_channels": ["website","youtube","x","linkedin"],
    "channels": {
        "website": {"binding":"PASS","profile_alignment":"LEGACY_PRODUCTION_DRIFT","readback":"PASS"},
        "youtube": {"binding":"PASS","profile_alignment":"PASS","readback":"PASS"},
        "x": {"binding":"PASS","profile_alignment":"DISPLAY_NAME_DRIFT","readback":"PASS"},
        "linkedin": {"binding":"PASS","profile_alignment":"PASS","readback":"PASS"}},
    "optional_channels": {"metricool": {"binding":"CONNECTED_NO_NETWORKS","profile_alignment":"N/A","readback":"PASS"}},
    "invariant": "DISTRIBUTION_PASS_REQUIRES_ALL_REQUIRED_CHANNELS_PASS"}


def make_surface(root: pathlib.Path, index: str = BASE_INDEX, readme: str = BASE_README, registry=REGISTRY, production_lock=PRODUCTION_LOCK, distribution_lock=DISTRIBUTION_LOCK) -> None:
    (root / "index.html").write_text(index, encoding="utf-8")
    (root / "README.md").write_text(readme, encoding="utf-8")
    (root / "openai-support.html").write_text(SUPPORT, encoding="utf-8")
    for rel in brand.OPENAI_LEGAL:
        (root / rel).write_text(LEGAL, encoding="utf-8")
    for rel in brand.TRUST_REQUIRED:
        (root / rel).write_text(TRUST_DOC, encoding="utf-8")
    d = root / "docs" / "brand"
    d.mkdir(parents=True)
    (d / "identity_registry_v1.json").write_text(json.dumps(registry), encoding="utf-8")
    (d / "production_lock_v1.json").write_text(json.dumps(production_lock), encoding="utf-8")
    (d / "distribution_lock_v1.json").write_text(json.dumps(distribution_lock), encoding="utf-8")
    landing = root / "apps" / "landing-publica"
    landing.mkdir(parents=True)
    for name in ("index.html", "index-es.html", "index-en-openai.html"):
        (landing / name).write_text(SECONDARY, encoding="utf-8")
    (landing / "README.md").write_text(SECONDARY_README, encoding="utf-8")
    (landing / "privacy.html").write_text(LEGAL, encoding="utf-8")
    (landing / "terms.html").write_text(LEGAL, encoding="utf-8")


class BrandContractTests(unittest.TestCase):
    def test_alias_matcher_distinguishes_markdown_emphasis_from_x_handle_underscores(self):
        self.assertFalse(brand._contains_alias("https://x.com/RumboIA_news", "RumboIA"))
        self.assertFalse(brand._contains_alias("@RumboIA_news", "RumboIA"))
        self.assertFalse(brand._contains_alias("@RumboIAx", "RumboIA"))
        self.assertTrue(brand._contains_alias("_RumboIA_", "RumboIA"))
        self.assertTrue(brand._contains_alias("__RumboIA__", "RumboIA"))
        self.assertTrue(brand._contains_alias("*RumboIA*", "RumboIA"))
        self.assertTrue(brand._contains_alias("**Rumbo**IA", "RumboIA"))
        self.assertFalse(brand._contains_alias("**RumboIA**x", "RumboIA"))
        self.assertFalse(brand._contains_alias("@Rumbo_IAx", "RumboIA"))

    def test_alias_matcher_decodes_html_entities_without_joining_lines(self):
        self.assertTrue(brand._contains_alias("Rumbo&nbsp;AI", "Rumbo AI"))
        self.assertTrue(brand._contains_alias("Rumbo&#32;AI", "Rumbo AI"))
        self.assertTrue(brand._contains_alias("RUMBO&#46;AI", "RUMBO.AI"))
        self.assertTrue(brand._contains_alias("Avan&#122;a", "Avanza"))
        self.assertTrue(brand._contains_alias("*Rumbo&nbsp;AI*", "Rumbo AI"))
        self.assertTrue(brand._contains_alias("Rumbo&#32;IA&#32;CRM", "Rumbo IA CRM"))
        self.assertFalse(brand._contains_alias("Rumbo\nAI", "Rumbo AI"))
        self.assertFalse(brand._contains_alias("RUMBO IA", "Rumbo AI"))
        self.assertFalse(brand._contains_alias("https://x.com/RumboIA_news", "RumboIA"))

    def test_entity_encoded_alias_is_rejected_on_publisher_support(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            page = root / "openai-support.html"
            page.write_text(page.read_text(encoding="utf-8") + "<p>Rumbo&nbsp;AI</p>", encoding="utf-8")
            errors = brand.verify(root)
            self.assertTrue(any("openai-support.html" in e and "Rumbo AI" in e for e in errors))

    def test_openai_support_is_required(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "openai-support.html").unlink()
            self.assertTrue(any("openai-support.html" in e for e in brand.verify(root)))

    def test_openai_legal_pages_are_required_and_enforce_brand_contract(self):
        for rel in brand.OPENAI_LEGAL:
            with self.subTest(page=rel), tempfile.TemporaryDirectory() as td:
                root = pathlib.Path(td); make_surface(root)
                page = root / rel
                page.unlink()
                self.assertTrue(any(rel.as_posix() in e for e in brand.verify(root)))
                page.write_text(LEGAL + "<p>Rumbo AI; fully autonomous</p>", encoding="utf-8")
                errors = brand.verify(root)
                self.assertTrue(any(rel.as_posix() in e and "non-canonical public alias" in e for e in errors))
                self.assertTrue(any(rel.as_posix() in e and "fully autonomous" in e for e in errors))
                self.assertFalse(any(rel.as_posix() in e and "human-control" in e for e in errors))

    def test_openai_support_rejects_legacy_crm_only_semantics(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "openai-support.html").write_text(
                "<title>RUMBO IA | AI CRM and Automation for Small Businesses</title>"
                "<p>Human control. One operating layer for customer work.</p>",
                encoding="utf-8",
            )
            errors = brand.verify(root)
            self.assertTrue(any("openai-support missing current brand semantic" in e for e in errors))
            self.assertTrue(any("legacy CRM-only semantic" in e for e in errors))

    def test_valid_surface_with_legal_pages_passes(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual([], brand.verify(root))

    def test_legal_pages_are_exempt_only_from_human_control_positioning(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            errors = brand.verify(root)
            self.assertFalse(any("privacy.html" in e and "human-control" in e for e in errors))
            self.assertFalse(any("terms.html" in e and "human-control" in e for e in errors))

    def test_legacy_positioning_scan_covers_html_outside_required_surfaces(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root, readme=BASE_README + "\nAsk about CRM integration.")
            (root / "extra.html").write_text("<p>Uni<em>fied</em>&nbsp;CRM</p>", encoding="utf-8")
            errors = brand.verify(root)
            self.assertIn("legacy public positioning present in extra.html: unified crm", errors)
            self.assertIn("legacy public positioning present in README.md: crm integration", errors)

    def test_disclosure_labels_and_nonpublic_html_do_not_form_claims(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root, index=BASE_INDEX + (
                "<details><summary>CRM</summary>Integration guide</details>"
                "<!-- Unified CRM -->"
                "<script>const note = 'CRM integration';</script>"
                '<div data-note="Unified CRM" title="CRM" aria-label="Integration"></div>'
            ))
            (root / "openai-support.html").write_text(
                SUPPORT + "<!-- AI CRM and automation for small businesses -->",
                encoding="utf-8",
            )
            self.assertEqual([], brand.verify(root))

    def test_visible_and_metadata_claims_on_public_html_are_reported_once(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root, index=BASE_INDEX + (
                '<meta name="description" content="Integraci&oacute;n&nbsp;de&#32;CRM">'
                "<p>Uni<em>fied</em> CRM</p>"
                '<img alt="CRM&#32;integration">'
            ))
            errors = brand.verify(root)
            self.assertCountEqual(
                errors,
                [f"legacy public positioning present in index.html: {claim}"
                 for claim in ("integración de crm", "unified crm", "crm integration")],
            )

    def test_both_readmes_reject_plain_and_emphasized_claims(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root)
            for rel in (brand.README, brand.SECONDARY_README):
                readme = root / rel
                original = readme.read_text(encoding="utf-8")
                for claim in ("Unified CRM", "Uni**fied** CRM", "Uni_fied_ CRM"):
                    with self.subTest(readme=rel, claim=claim):
                        readme.write_text(original + "\n\n" + claim, encoding="utf-8")
                        self.assertEqual(
                            [f"legacy public positioning present in {rel.as_posix()}: unified crm"],
                            brand.verify(root),
                        )
                readme.write_text(original, encoding="utf-8")

    def test_legal_pages_still_reject_unsupported_claims(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            p = root / "apps/landing-publica/privacy.html"
            p.write_text(LEGAL + "<p>fully autonomous</p>", encoding="utf-8")
            self.assertTrue(any("privacy.html" in e and "fully autonomous" in e for e in brand.verify(root)))

    def test_legal_pages_still_reject_noncanonical_aliases(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            p = root / "apps/landing-publica/terms.html"
            p.write_text(LEGAL + "<p>Rumbo AI</p>", encoding="utf-8")
            self.assertTrue(any("terms.html" in e and "non-canonical public alias" in e for e in brand.verify(root)))

    def test_noncanonical_brand_is_rejected_on_primary(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root, BASE_INDEX + "<p>Avanza</p>")
            self.assertTrue(any("non-canonical brand present" in e for e in brand.verify(root)))

    def test_noncanonical_brand_is_rejected_on_secondary(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "apps/landing-publica/index-es.html").write_text(SECONDARY + "<p>Avanza</p>", encoding="utf-8")
            self.assertTrue(any("non-canonical brand present" in e for e in brand.verify(root)))

    def test_rumbo_labs_collision_is_explicitly_noncanonical(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual(("SAFE_STOP", "non_canonical"), brand.admit_identity("RUMBO Labs", "PUBLIC_EXPRESSION", root))

    def test_unknown_identity_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual(("SAFE_STOP", "unknown_identity"), brand.admit_identity("InventedCo", "PARENT_BRAND", root))

    def test_wrong_role_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual(("SAFE_STOP", "role_not_allowed"), brand.admit_identity("RUMBO-IA", "PARENT_BRAND", root))

    def test_known_parent_passes_case_insensitive(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual(("PASS", "authorized_identity_role"), brand.admit_identity("rumbo", "PARENT_BRAND", root))

    def test_missing_registry_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "docs/brand/identity_registry_v1.json").unlink()
            self.assertTrue(any("registry" in e for e in brand.verify(root)))

    def test_registry_overlap_fails_closed_case_insensitive(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); bad = dict(REGISTRY); bad["non_canonical"] = ["rumbo"]
            make_surface(root, registry=bad)
            self.assertTrue(any("overlap" in e for e in brand.verify(root)))

    def test_unknown_role_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            self.assertEqual(("SAFE_STOP", "unknown_role"), brand.admit_identity("RUMBO", "CEO_BRAND", root))

    def test_claim_normalization_catches_case_and_punctuation(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root, BASE_INDEX + "<p>GUARANTEED—ROI</p>")
            self.assertTrue(any("guaranteed roi" in e for e in brand.verify(root)))

    def test_extra_marketing_html_requires_human_control(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "apps/landing-publica/campaign.html").write_text("<title>RUMBO IA</title><p>Campaign</p>", encoding="utf-8")
            self.assertTrue(any("campaign.html" in e and "human-control" in e for e in brand.verify(root)))

    def test_extra_marketing_html_scans_claims(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "apps/landing-publica/campaign.html").write_text(SECONDARY + "<p>fully-autonomous</p>", encoding="utf-8")
            self.assertTrue(any("campaign.html" in e and "fully autonomous" in e for e in brand.verify(root)))

    def test_missing_required_secondary_surface_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "apps/landing-publica/index-es.html").unlink()
            self.assertTrue(any("index-es.html" in e for e in brand.verify(root)))

    def test_secondary_readme_requires_publication_boundary(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "apps/landing-publica/README.md").write_text("# RUMBO IA\nHuman-controlled candidate.", encoding="utf-8")
            errors = brand.verify(root)
            self.assertTrue(any("publication/production authority boundary" in e for e in errors))
            self.assertTrue(any("publication receipt" in e for e in errors))

    def test_primary_rejects_stale_candidate_copy_that_denies_production(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            stale = BASE_INDEX + "<p><strong>Vista candidata.</strong> Demo y ejemplos con datos simulados. No representa resultados de clientes ni producción desplegada.</p>"
            make_surface(root, index=stale)
            errors = brand.verify(root)
            self.assertTrue(any("stale candidate" in e for e in errors), errors)

    def test_primary_readme_requires_main_production_boundary(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root, readme="# RUMBO IA\nHuman-controlled AI CRM.")
            self.assertTrue(any("main-vs-production" in e for e in brand.verify(root)))

    def test_readme_rejects_legacy_crm_latam_positioning(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            legacy = BASE_README + "\nHuman-controlled AI CRM and workflow automation for small businesses in Latin America."
            make_surface(root, readme=legacy)
            errors = brand.verify(root)
            self.assertTrue(any("README contains legacy CRM/LATAM positioning" in e for e in errors), errors)

    def test_readme_rejects_original_legacy_crm_latam_positioning(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            legacy = BASE_README + "\nHuman-controlled AI CRM and automation for small businesses in Latin America."
            make_surface(root, readme=legacy)
            errors = brand.verify(root)
            self.assertTrue(any("README contains legacy CRM/LATAM positioning" in e for e in errors), errors)

    def test_nonlegal_trust_page_requires_human_control(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "security.html").write_text(
                "<title>RUMBO IA Security</title><p>Operational security controls.</p>",
                encoding="utf-8",
            )
            errors = brand.verify(root)
            self.assertTrue(any("security.html" in e and "human-control" in e for e in errors), errors)

    def test_trust_center_required_surfaces_fail_closed_when_missing(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "trust-center.html").unlink()
            errors = brand.verify(root)
            self.assertTrue(any("trust-center.html" in e for e in errors), errors)

    def test_missing_production_lock_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "docs/brand/production_lock_v1.json").unlink()
            self.assertTrue(any("production authority lock invalid" in e for e in brand.verify(root)))

    def test_invalid_production_lock_sha_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); bad = dict(PRODUCTION_LOCK); bad["application_sha"] = "abc"
            make_surface(root, production_lock=bad)
            self.assertTrue(any("application_sha" in e for e in brand.verify(root)))

    def test_production_lock_must_bind_canonical_registry(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); bad = dict(PRODUCTION_LOCK); bad["registry_issue"] = "RUMBO-IA/Rumbo#999"
            make_surface(root, production_lock=bad)
            self.assertTrue(any("canonical registry" in e for e in brand.verify(root)))

    def test_production_lock_requires_valid_pre_transaction_baseline(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            bad = dict(PRODUCTION_LOCK)
            bad["pre_transaction_application_sha"] = "invalid"
            make_surface(root, production_lock=bad)
            self.assertTrue(any("pre_transaction_application_sha" in e for e in brand.verify(root)))

    def test_production_lock_rejects_baseline_equal_to_release_target(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            bad = dict(PRODUCTION_LOCK)
            bad["pre_transaction_deployment_id"] = bad["deployment_id"]
            make_surface(root, production_lock=bad)
            self.assertTrue(any("baseline must differ" in e for e in brand.verify(root)))

    def test_reconciled_production_lock_uses_restored_authority_without_new_baseline_pair(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            reconciled = dict(PRODUCTION_LOCK)
            reconciled["transaction_state"] = "RECONCILED"
            reconciled["application_sha"] = "44c625c65e047fdec06a5bef7064d2de6bed48ba"
            reconciled["deployment_id"] = "dpl_Previous123"
            reconciled["source_branch"] = "fix/public-lineage-regression-v50-clean-20261005"
            reconciled["owner_authorization_comment_id"] = 6001040749
            reconciled.pop("pre_transaction_application_sha", None)
            reconciled.pop("pre_transaction_deployment_id", None)
            readme = BASE_README.replace(PRODUCTION_LOCK["application_sha"], reconciled["application_sha"])
            readme = readme.replace(PRODUCTION_LOCK["deployment_id"], reconciled["deployment_id"])
            make_surface(root, readme=readme, production_lock=reconciled)
            self.assertEqual([], brand.verify(root))

    def test_promotion_completed_production_lock_preserves_live_release_and_baseline_binding(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            completed = dict(PRODUCTION_LOCK)
            completed["transaction_state"] = "PROMOTION_COMPLETED"
            make_surface(root, production_lock=completed)
            self.assertEqual([], brand.verify(root))

    def test_production_lock_rejects_unknown_transaction_state(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            bad = dict(PRODUCTION_LOCK)
            bad["transaction_state"] = "RETRY_WITHOUT_REAUTH"
            make_surface(root, production_lock=bad)
            self.assertTrue(any("transaction_state" in e for e in brand.verify(root)))

    def test_readme_production_binding_must_match_lock(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            readme = BASE_README.replace(PRODUCTION_LOCK["deployment_id"], "dpl_UNAUTHORIZED123")
            make_surface(root, readme=readme)
            self.assertTrue(any("deployment_id" in e and "authorized lock" in e for e in brand.verify(root)))


    def test_missing_distribution_lock_fails_closed(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); make_surface(root)
            (root / "docs/brand/distribution_lock_v1.json").unlink()
            self.assertTrue(any("distribution lock invalid" in e for e in brand.verify(root)))

    def test_distribution_pass_rejects_incomplete_required_channel(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); bad = json.loads(json.dumps(DISTRIBUTION_LOCK)); bad["overall_status"] = "PASS"
            make_surface(root, distribution_lock=bad)
            self.assertTrue(any("distribution PASS forbidden" in e for e in brand.verify(root)))

    def test_distribution_pass_accepts_all_required_channels_complete(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td); good = json.loads(json.dumps(DISTRIBUTION_LOCK)); good["overall_status"] = "PASS"
            for name in good["required_channels"]:
                good["channels"][name] = {"binding":"PASS","profile_alignment":"PASS","readback":"PASS"}
            make_surface(root, distribution_lock=good)
            self.assertEqual([], brand.verify(root))

    def test_canonical_x_handle_is_not_rejected_as_a_rumboia_alias_substring(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            canonical_x = BASE_INDEX + '<a href="https://x.com/RumboIAx">@RumboIAx</a>'
            make_surface(root, index=canonical_x)
            errors = brand.verify(root)
            self.assertFalse(
                any("non-canonical public alias" in error for error in errors),
                errors,
            )

    def test_markdown_emphasis_does_not_hide_standalone_rumboia_alias(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root, index=BASE_INDEX + "<p><em>RumboIA</em></p>")
            self.assertTrue(
                any("non-canonical public alias" in error for error in brand.verify(root))
            )

    def test_standalone_rumboia_alias_remains_rejected(self):
        with tempfile.TemporaryDirectory() as td:
            root = pathlib.Path(td)
            make_surface(root, index=BASE_INDEX + "<p>RumboIA</p>")
            self.assertTrue(
                any("non-canonical public alias" in error for error in brand.verify(root))
            )

    def test_required_palette_contains_brand_board_primary_colors(self):
        for color in ("#171918", "#f2efe7", "#e66a2c", "#54788a"):
            self.assertIn(color, brand.REQUIRED_PRIMARY_COLORS)


if __name__ == "__main__":
    unittest.main()
