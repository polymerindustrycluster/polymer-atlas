#!/usr/bin/env python3
"""Unit and planted-defect tests for scripts/batch_enrich.py and scripts/packet_integrator.py.

Per AGENTS.md §2a rule 4, every guard this tooling enforces is tested with an explicit
planted defect proving the check rejects it, plus a full end-to-end synthetic round-trip
whose resulting BINDING_PROOF.csv is verified directly against check_evidence_binding.proof_problem().
"""
import csv
import hashlib
import io
import json
import re
import sys
import tempfile
import time
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import batch_enrich as be  # noqa: E402
import check_evidence_binding as ceb  # noqa: E402
import packet_integrator as pi  # noqa: E402
import facts  # noqa: E402
import value_basis  # noqa: E402


SAMPLE_HTML_ACME = (
    b"<!doctype html><html><body><main>"
    b"<h1>Acme Polymer Molding LLC</h1>"
    b"<p>Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts "
    b"for automotive OEM and medical device customers across North America.</p>"
    b"<p>We hold ISO 9001:2015 quality certification at our manufacturing facility.</p>"
    b"</main></body></html>"
)

SAMPLE_HTML_BETA = (
    b"<!doctype html><html><body><main>"
    b"<h1>Beta Elastomers Corp</h1>"
    b"<p>Beta Elastomers Corp manufactures silicone gaskets via compression molding and liquid silicone "
    b"rubber processing for aerospace and defense applications.</p>"
    b"</main></body></html>"
)

SAMPLE_HTML_PII = (
    b"<!doctype html><html><body><main>"
    b"<p>Contact john.smith@acmepolymer.com for custom injection molding quotes today.</p>"
    b"<p>Call Mob: 330-555-0199 for blow molding engineering support right away.</p>"
    b"<p>Reach sales@acmepolymer.com for custom injection molding quotes and polyolefin parts.</p>"
    b"</main></body></html>"
)


def make_mini_repo(base: Path) -> tuple[Path, Path]:
    """Create a self-contained temporary repo layout + outside captures directory."""
    repo = base / "repo"
    captures = base / "outside_captures"
    (repo / "data").mkdir(parents=True)
    (repo / "tasks").mkdir()
    vocab = Path("docs/schema/vocab.json")
    (repo / vocab).parent.mkdir(parents=True)
    (repo / vocab).write_bytes((ROOT / vocab).read_bytes())
    captures.mkdir(parents=True)

    # Write minimal organizations_OH.csv
    org_cols = [
        "org_id", "legal_name", "trade_names", "status", "verification_tier",
        "ring_primary", "website", "hq_city", "hq_state", "processes_other_note",
        "materials_other_note", "employee_band_ohio", "pic_member",
    ]
    with (repo / "data" / "organizations_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=org_cols, lineterminator="\n")
        w.writeheader()
        w.writerow({
            "org_id": "ORG-000001", "legal_name": "Acme Polymer Molding LLC", "trade_names": "",
            "status": "active", "verification_tier": "A", "ring_primary": "1",
            "website": "https://acmepolymer.com", "hq_city": "Akron", "hq_state": "OH",
        })
        w.writerow({
            "org_id": "ORG-000002", "legal_name": "Beta Elastomers Corp", "trade_names": "",
            "status": "active", "verification_tier": "B", "ring_primary": "1",
            "website": "https://betaelastomers.com", "hq_city": "Cleveland", "hq_state": "OH",
        })
        w.writerow({
            "org_id": "ORG-000003", "legal_name": "Gamma Polymer Lab Inc", "trade_names": "",
            "status": "active", "verification_tier": "A", "ring_primary": "3",
            "website": "https://gammapolymerlab.com", "hq_city": "Kent", "hq_state": "OH",
        })

    # Write minimal evidence_organizations_OH.csv
    with (repo / "data" / "evidence_organizations_OH.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=facts.EVIDENCE, lineterminator="\n")
        w.writeheader()
        w.writerow({
            "evidence_id": "EVD-000100", "record_table": "organizations", "record_id": "ORG-000001",
            "claim_type": "existence", "claim_detail": "Seed existence row",
            "source_class": "own_site", "source_ref": "https://acmepolymer.com/",
            "observed_date": "2026-10-30", "tier_effect": "supports_A",
            "created_by": "seed", "notes": "", "address_role": "",
        })

    # Write empty archive_links.csv
    with (repo / "data" / "archive_links.csv").open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=facts.ARCHIVE, lineterminator="\n")
        w.writeheader()

    # Beta holds one value already; data/ is filled from the facts
    held = dict.fromkeys(facts.COLS, "") | {"record_id": "ORG-000002", "field": "processes", "value": "compression_molding", "basis": "unproven", "in_record": "yes", "batch": "seed"}
    pi.write_csv_atomic(repo / "data" / "facts" / "seed.csv", [held], facts.COLS)
    facts.fill(repo)
    return repo, captures


def write_capture(captures: Path, html: bytes) -> str:
    sha = hashlib.sha256(html).hexdigest()
    (captures / f"{sha}.html").write_bytes(html)
    return sha


class TestBatchEnrichmentAndIntegrator(unittest.TestCase):
    parallel_safe = True

    def test_capture_cache_inside_repo_is_refused(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = make_mini_repo(Path(tmp))
            inside = repo / "captures_bad"
            inside.mkdir()
            with self.assertRaises(ValueError):
                be.ensure_outside_repo(inside, repo)

    def test_privacy_guard_planted_defects(self):
        self.assertTrue(be.check_quote_privacy("Contact john.smith@acmepolymer.com for molding"))
        self.assertTrue(be.check_quote_privacy("Email jane [at] acmepolymer.com for details"))
        self.assertTrue(be.check_quote_privacy("Call Mob: 330-555-0199 for engineering help"))
        self.assertTrue(be.check_quote_privacy("Reach our engineer at ext. 4412 for details"))
        self.assertTrue(be.check_quote_privacy("Redacted block ████ in quote"))
        self.assertTrue(be.check_quote_privacy("Line one\nLine two"))
        self.assertEqual(be.check_quote_privacy("Our Akron plant specializes in custom injection molding"), "")

    def test_an_email_is_caught_whatever_stands_around_it(self):
        for text in ("Write to jane.doe@acme.example.", "Write to jane.doe@acme.example, or call.", "(jane.doe@acme.example)", "<jane.doe@acme.example>;",
                     "jane.doe@acme.example-", "jane.doe@acme.example_", "jane.doe @ acme.example", "jane.doe@localhost", "sales@acme.example. jane.doe@acme.example.",
                     "jane!@acme.example", "jane&sales@acme.example", "jane/sales@acme.example", '"jane doe"@acme.example', "jane(x)@acme.example", "jane'sales@acme.example",
                     "jane  @  acme.example", "jane@[192.0.2.1]", "sales@acme.example@jane.example", "jane|sales@acme.example", "jane%40acme.example",
                     "jane%2540acme.example", "jane&#64;acme.example", "jane&commat;acme.example", "jane\ufe6bacme.example"):
            quote = "Custom injection molding of parts. " + text
            self.assertEqual(be.check_quote_privacy(quote), "manual_review_at_sign_in_quote", text)
            self.assertNotIn("jane", be.mask_pii(quote), text)
        for text in ("Write to sales@acme.example.", "Email:info@acme.example, or (sales@acme.example)", "Follow us @acme for news", "Open 9 to 5 @ our plant"):
            self.assertEqual(be.check_quote_privacy("Custom injection molding of parts. " + text), "manual_review_at_sign_in_quote", text)
        for text in ("Up to 50% off", "R&D of 30% glass, PA6+PA66", "see https://acme.example/a/b.html"):
            self.assertEqual(be.mask_pii(text), text)
        for text in ("100%ABS & 30% glass", "R&amp;D of parts", "https://acme.example/a%20b", "https://acme.example/a?x=1&y=2"):  # could hide one
            self.assertEqual(be.mask_pii(text), "[redacted-text]")

    def test_a_personal_contact_in_any_packet_cell_stops_the_plan(self):
        packet = {"ADMITTED.csv": be.CANDIDATE_COLS, "READS.csv": be.READ_COLS, "HELD.csv": be.HELD_COLS}
        page = "https://acme.example/a/"
        clean = {"candidate_id": "CND-000001", "batch_id": "0123456789ab", "claim_digest": "2165550142ab", "record_table": "sites", "record_id": "SITE-000001",
                 "org_id": "ORG-000001", "field": "processes", "scope": "record", "url": page, "capture": f"https://web.archive.org/web/20261220120000id_/{page}",
                 "capture_date": "2026-12-20", "reader_date": "2026-12-21", "capture_sha256": "2165550142" + "a" * 54, "quote_offset": "1234567",
                 "verdict": "VERIFIED", "raw_verdict": "STATED", "quote": "Custom injection molding of parts"}
        with tempfile.TemporaryDirectory() as tmp:
            def errors(name, **cells):
                for n, cols in packet.items():
                    pi.write_csv_atomic(Path(tmp) / n, [{c: "" for c in cols} | {k: v for k, v in (clean | (cells if n == name else {})).items() if k in cols}], cols)
                return pi.packet_text_errors(Path(tmp))
            self.assertEqual(errors(""), [])
            self.assertEqual(errors("ADMITTED.csv", scope="group"), [])
            self.assertIn("scope does not have the form", errors("ADMITTED.csv", scope="the whole plant")[0])
            for name, cols in packet.items():
                for col in cols:
                    for contact in ("ask jane.doe@acme.example", "ask%20jane.doe%40acme.example", "jane|sales@acme.example", "cell 216-555-0142"):
                        got = errors(name, **{col: contact})
                        self.assertTrue(got and "jane" not in str(got) and "0142" not in str(got), (name, col, got))
                    with self.assertRaisesRegex(ValueError, name):
                        pi.build_plan(Path(tmp), Path(tmp), "t-pii", "antigravity t-pii", "2026-12-25", "google")
            for tail in ("?ask=jane.doe%40acme.example", "?ask=jane.doe%2540acme.example", "?m=2165550142", "?m=216%20555%200142", "?m=216+555+0142", "?cell=555-0142",
                         "216-555-0142/", "?m=%2B442079460958",
                         "?next=%2Fquote%3Fm%3D216%2B555%2B0142", "?a=%252Fquote%253Fnext%253D%25252Fq%25253Fm%25253D216%25252B555%25252B0142",
                         "?next=%2Fq%3Fm%3Dmobile%250D%250A555-0142", "?next=%2Fq%3Fpersonal_mobile_number%3D%28216+%29+555+0142", "?mobile_number=555_0142"):
                self.assertIn("url may hold", str(errors("ADMITTED.csv", url=page + tail)), tail)
                self.assertIn("capture may hold", str(errors("READS.csv", capture=clean["capture"] + tail)), tail)
            for contact in ("+44 7700 900142", "+44:7700:900142", "(+44) 7700-900142", "jane [at] acme [dot] example", "jane (at) acme.example",
                            "jane <at> acme <dot> example", "jane [[at]] acme [[dot]] example", "07700 900142"):
                query = urllib.parse.urlencode({"personalMobile": contact})
                for tail in (query, urllib.parse.urlencode({"next": "/q?" + query})):
                    self.assertIn("url may hold", str(errors("ADMITTED.csv", url=f"{page}?{tail}")), tail)
                    self.assertIn("reader_reason may hold", str(errors("READS.csv", reader_reason=f"see {page}?{tail}")), tail)
            for contact in ("jane [[at]] acMe.com", "jane <at> acMe [dot] com", "jane [[at]] acme.example", "jane -at- acme.com", "jane_at_acme.com", "jane/[[at]]/acMe/com",
                            "jane at acme sales dot com", "jane_at_acme.ca", "jane_at_acme.us", "jane at acme.pdf.ca", "jane (a) acme.de", "jane arroba acme.mx", "jane-acme.plastics", "jane\u200b_a\u200bt_acme.ca",
                            "jane \uff20 acme.ca", "jane at acme\uff0eca", "jane [a] acme dot ca", "jane at acme.py",
                            "jane arroba acme[.]ca", "jane (a) acme ( . ) us", "_jane (a) acme.ca_", "_jane arroba acme<.>de_"):
                for text in (contact, f"see /q?m={contact}", *(f"see {page}?{urllib.parse.urlencode({'next': '/q?' + urllib.parse.urlencode({'m': contact})})}",)):
                    for col in ("quote", "reader_reason"):
                        got = str(errors("READS.csv", **{col: "Custom injection molding of parts " + text}))
                        self.assertTrue(col in got and "jane" not in got, (col, text, got))
                    self.assertNotIn("jane", be.mask_pii(text), text)
                self.assertIn("url may hold", str(errors("ADMITTED.csv", url=page + contact)), contact)
            for tail in ("?id=1", "#top", "b%20c", "b+c", "personalMobile/07700/900142", "jane/at/acme/dot/com"):
                self.assertIn("url may hold", str(errors("ADMITTED.csv", url=page + tail)), tail)
            for sep in ("&plus;", "%2B", "&#10;", " ) ", "%0D%0A"):
                coded = f"see /q?m=216{sep}555{sep}0142 for parts"
                for _ in range(5):
                    masked = be.mask_pii(coded)
                    self.assertFalse(any(d in masked for d in ("216", "555", "0142")), (sep, masked))
                    coded = urllib.parse.quote(coded)
            for col in ("quote", "reader_reason"):
                got = str(errors("READS.csv", **{col: "Custom injection molding of parts https://acme.example/q?m=216+555+0142"}))
                self.assertTrue(col in got and "0142" not in got, got)
            errors("")
            card = Path(tmp) / "SCORECARD.json"
            card.write_text(json.dumps({"gate_status": "PASS", "batch_id": "2165550142ab", "plant_far_wilson_95": [0.0, 0.5615], "plant_failures": [
                {"item_id": "VRF-2165550142ab-000001-0123456789ab", "field": "processes", "reason": "It says so."}]}), encoding="utf-8")
            self.assertEqual(pi.packet_text_errors(Path(tmp)), [])
            for text in ('{"reason": "cell 216-555-0142"}', '{"reason": "https://acme.example/q?m=216+555+0142"}', '{"reason": "jane\\u0040acme.example"}', '{"reason": 2165550142}', '{"jane@acme.example": 1}',
                         '{"reason": "jane@acme.example", "reason": ""}', '[["jane@acme.example"]]', '{"batch_id": "jane@acme.example"}', '{} jane@acme.example'):
                card.write_text(text, encoding="utf-8")
                got = str(pi.packet_text_errors(Path(tmp)))
                self.assertTrue("SCORECARD.json" in got and "jane" not in got, text)
            card.unlink()
            pi.write_csv_atomic(Path(tmp) / "READS.csv", [{c: clean.get(c, "") for c in be.READ_COLS}] * 2, be.READ_COLS)
            self.assertIn("candidate_id stands twice", str(pi.packet_text_errors(Path(tmp))))
            errors("")
            with (Path(tmp) / "HELD.csv").open("a", encoding="utf-8") as fh:
                fh.write("a,b,c,d,e,f,g,h,i,one cell too many\n")
            self.assertIn("wrong number of cells", pi.packet_text_errors(Path(tmp))[0])
            pi.write_csv_atomic(Path(tmp) / "HELD.csv", [], (*be.HELD_COLS, "contact"))
            self.assertIn("columns are not", pi.packet_text_errors(Path(tmp))[0])

    def score(self, base, answers, field="processes", value="injection_molding"):
        """Score one candidate whose quote is the page's first sentence; answers(row) gives the reader's reply or replies."""
        repo, captures = make_mini_repo(base)
        quote = "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts"
        cand = {"candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001", "org_id": "ORG-000001",
                "field": field, "value": value, "scope": "record", "url": "https://acmepolymer.com/a/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/a/", "capture_date": "2026-12-20",
                "capture_sha256": write_capture(captures, SAMPLE_HTML_ACME), "quote_offset": str(ceb.capture_text(SAMPLE_HTML_ACME).index(quote)),
                "quote": quote, "builder_family": "google", "builder_model": "g", "extract_reason": "ok"}
        pi.write_csv_atomic(base / "CANDIDATES.csv", [cand], be.CANDIDATE_COLS)
        be.main(["--repo-root", str(repo), "prepare-verify", "--candidates", str(base / "CANDIDATES.csv"), "--captures", str(captures),
                 "--provider", "openai", "--reader-family", "openai", "--model", "o", "--min-plants", "3", "--seed", "7", "--out-dir", str(base)])
        with (base / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
            replies = [(r["item_id"], a) for r in csv.DictReader(fh) for a in answers(r)]
        (base / "OUT.jsonl").write_text("".join(json.dumps({"custom_id": i, "output": a}) + "\n" for i, a in replies), encoding="utf-8")
        rc = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(base / "CANDIDATES.csv"), "--plants-key", str(base / "PLANTS_KEY.csv"),
                      "--batch-output", str(base / "OUT.jsonl"), "--captures", str(captures), "--reader-family", "openai", "--reader-model", "o",
                      "--reader-date", "2026-12-25", "--out-dir", str(base)])
        return rc, json.loads((base / "SCORECARD.json").read_text(encoding="utf-8"))

    def test_a_reader_that_rests_on_another_passage_admits_nothing(self):
        inside, other = "custom injection molding and blow molding", "We hold ISO 9001:2015 quality certification at our manufacturing facility."
        for quote, admitted in ((inside, 1), (other, 0), ("", 0), ("injection molding", 0), (inside + " of polypropylene parts for automotive OEM", 0)):
            with tempfile.TemporaryDirectory() as tmp:
                rc, card = self.score(Path(tmp), lambda r: [{"verdict": "NOT_STATED"} if r["is_plant"] == "true" else {"verdict": "STATED", "quote": quote}])
                self.assertEqual((rc, card["admitted_count"], card["escalate_count"]), (0, admitted, 1 - admitted), quote)

    def test_a_planted_error_is_never_a_value_that_the_batch_claims(self):
        """A list of materials gives one claim a material. A plant drawn from the same list would be true, and an honest reader would trip the stop line."""
        orgs = {"ORG-1": {"ring_primary": "1", "materials": "pvc"}, "ORG-2": {"ring_primary": "1", "materials": ""}}
        vocab = {"materials": {"abs", "epdm", "nylon_pa", "other_specified_in_notes", "pvc", "sbr"}}
        claims = [dict(candidate_id=f"C{n}", record_table="organizations", record_id=o, org_id=o, field="materials", value=v, url="u", capture_sha256="0", quote=f"Quote {n}")
                  for n, (o, v) in enumerate([("ORG-1", "abs"), ("ORG-1", "epdm"), ("ORG-1", "sbr"), ("ORG-2", "abs"), ("ORG-2", "nylon_pa")])]
        false = {"ORG-1": {"nylon_pa"}, "ORG-2": {"epdm", "pvc", "sbr"}}
        with mock.patch.object(be, "allowed_values", lambda field, ring, v: set(v[field])):
            plants = [p for seed in range(40) for p in be.build_planted_negatives(claims, vocab, orgs, {}, 1, 0, seed)]
        self.assertEqual({p["plant_kind"] for p in plants}, {"wrong_vocab_claim", "other_company_quote"})
        for p in plants:
            self.assertIn(p["value"], false[p["record_id"]])

    def test_a_claim_with_nothing_false_left_does_not_shrink_the_test_of_the_reader(self):
        """A company that claims every value on the list can carry no planted error, so other claims carry them. If too few can, no reading starts."""
        vocab = {"certifications": {f"cert_{n}" for n in range(14)}, "materials": {"abs", "epdm", "nylon_pa", "pp", "pvc", "sbr", "tpo"}}
        orgs = {"ORG-1": {"ring_primary": "1"}, "ORG-2": {"ring_primary": "1"}}
        claim = lambda n, org, field, value: dict(candidate_id=f"C{n}", record_table="organizations", record_id=org, org_id=org, field=field, value=value, url="u", capture_sha256=f"copy {n}", quote=f"Quote {org}")
        full = [claim(n, "ORG-1", "certifications", v) for n, v in enumerate(sorted(vocab["certifications"]))]
        claims = full + [claim(20 + n, "ORG-2", "materials", v) for n, v in enumerate(("abs", "epdm", "pvc"))]
        with mock.patch.object(be, "allowed_values", lambda field, ring, v: set(v[field])):
            for seed in range(40):
                plants = be.build_planted_negatives(claims, vocab, orgs, {}, 0.1, 3, seed)
                self.assertEqual(len({(p["record_id"], p["field"], p["value"], p["quote"]) for p in plants}), 3, seed)
                self.assertEqual({p["record_id"] for p in plants}, {"ORG-2"})
            for claims in (full, full + [claim(30 + n, "ORG-2", "materials", v) for n, v in enumerate(("abs", "epdm", "nylon_pa", "pp", "pvc"))]):
                with self.assertRaisesRegex(ValueError, "too few to test a reader"):
                    be.build_planted_negatives(claims, vocab, orgs, {}, 0.1, 3, 7)
            two = [claim(1, "ORG-1", "certifications", "cert_1"), claim(2, "ORG-2", "materials", "abs")]  # each claim gets both ways to plant, so neither runs dry
            for seed in range(40):
                self.assertEqual(len(be.build_planted_negatives(two, vocab, orgs, {}, 0, 12, seed)), 12)

    def test_a_second_answer_cannot_hide_a_planted_false_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc, card = self.score(Path(tmp), lambda r: [{"verdict": "STATED"}, {"verdict": "NOT_STATED"}] if r["is_plant"] == "true" else [{"verdict": "STATED"}])
            self.assertEqual((rc, card["gate_status"]), (2, "HOLD_BATCH"))
            self.assertIn("duplicate_response", card["stop_reasons"][0])

    def test_a_field_the_table_lacks_is_refused_at_every_step(self):
        site = {"site_id": "SITE-000001", "org_id": "ORG-000001", "processes": "", "materials": "", "markets_served": ""}
        self.assertEqual(be.table_fields(site), ["processes", "materials", "markets_served"])
        cand = {"candidate_id": "CND-000001", "record_table": "sites", "record_id": "SITE-000001", "field": "certifications", "value": "iso_9001"}
        with self.assertRaisesRegex(ValueError, "have no 'certifications' column"):
            pi.validate_candidate_and_read(cand, {}, {"ORG-000001": {"org_id": "ORG-000001"}}, {"SITE-000001": site}, be.load_vocab(), Path("."), "2026-12-25", "google")

    def test_words_after_800_are_not_a_phone_number(self):
        for quote in ("We run over 800 molded polypropylene parts a day.", "Our 800-series presses mold polypropylene parts.", "More than 1 800 tons of polypropylene each year.", "An 800 TON press molds polypropylene parts.", "An 800-ton press molds polypropylene parts.", "Presses of 500/800 tons mold polypropylene parts.", "File 3f2a-877-a38e69fed6f3 lists polypropylene parts.",
                      "Injection molding plant at 800 MANOR PARK DR in Columbus.", "Injection molding plant at 1800 E NEWLANDS DR in Fernley."):
            self.assertEqual(be.check_quote_privacy(quote), "", quote)

    def test_a_long_run_of_marks_is_read_quickly(self):
        start = time.monotonic()
        for text in ("1-800" + "-" * 50000, "1" + "-" * 50000 + "800-PLASTIC", "800-" * 12000, "1 (800) " * 6000):
            be.PHONE_NUM_RE.search(text)
        self.assertLess(time.monotonic() - start, 5)

    def test_ring3_process_vocab_enforced(self):
        vocab = be.load_vocab()
        ring1 = be.allowed_values("processes", "1", vocab)
        ring3 = be.allowed_values("processes", "3", vocab)
        self.assertIn("injection_molding", ring1)
        self.assertNotIn("testing_lab", ring1)
        self.assertIn("testing_lab", ring3)

    def test_parse_all_provider_batch_shapes(self):
        # OpenAI
        cid, payload, err = be.parse_batch_response_line({
            "custom_id": "V1",
            "response": {"status_code": 200, "body": {"choices": [{"message": {"content": '{"verdict":"STATED"}'}}]}},
        })
        self.assertEqual((cid, payload, err), ("V1", {"verdict": "STATED"}, ""))
        # Anthropic
        cid, payload, err = be.parse_batch_response_line({
            "custom_id": "V2",
            "result": {"type": "succeeded", "message": {"content": [{"type": "text", "text": '```json\n{"verdict":"WRONG"}\n```'}]}},
        })
        self.assertEqual((cid, payload, err), ("V2", {"verdict": "WRONG"}, ""))
        # Gemini
        cid, payload, err = be.parse_batch_response_line({
            "key": "V3",
            "response": {"candidates": [{"content": {"parts": [{"text": '{"verdict":"NOT_STATED"}'}]}}]},
        })
        self.assertEqual((cid, payload, err), ("V3", {"verdict": "NOT_STATED"}, ""))
        # Generic
        cid, payload, err = be.parse_batch_response_line({"custom_id": "V4", "output": {"claims": []}})
        self.assertEqual((cid, payload, err), ("V4", {"claims": []}, ""))

    def test_end_to_end_pipeline_with_planted_negatives_and_binding_gate_replay(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            work = base / "work"
            work.mkdir()

            sha_acme = write_capture(captures, SAMPLE_HTML_ACME)
            sha_beta = write_capture(captures, SAMPLE_HTML_BETA)
            sha_pii = write_capture(captures, SAMPLE_HTML_PII)

            frame_csv = work / "frame.csv"
            with frame_csv.open("w", newline="", encoding="utf-8") as fh:
                w = csv.DictWriter(fh, fieldnames=["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])
                w.writeheader()
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000001",
                    "url": "https://acmepolymer.com/capabilities/",
                    "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/",
                    "capture_date": "2026-12-20", "capture_sha256": sha_acme,
                })
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000002",
                    "url": "https://betaelastomers.com/about/",
                    "capture": "https://web.archive.org/web/20261221120000id_/https://betaelastomers.com/about/",
                    "capture_date": "2026-12-21", "capture_sha256": sha_beta,
                })
                w.writerow({
                    "record_table": "organizations", "record_id": "ORG-000001",
                    "url": "https://acmepolymer.com/contact/",
                    "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                    "capture_date": "2026-12-20", "capture_sha256": sha_pii,
                })

            # Step 1: prepare-extract (Gemini Flash)
            rc = be.main([
                "--repo-root", str(repo), "prepare-extract",
                "--frame", str(frame_csv), "--captures", str(captures),
                "--provider", "gemini", "--model", "gemini-2.5-flash-lite",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((work / "EXTRACT_BATCH.jsonl").is_file())
            with (work / "EXTRACT_MANIFEST.csv").open(newline="", encoding="utf-8") as fh:
                ext_cids = [r["custom_id"] for r in csv.DictReader(fh)]
            self.assertEqual(len(ext_cids), 3)

            # Mock Family A (google) batch output containing valid claims + planted bad claims
            ext_out = work / "EXTRACT_OUT.jsonl"
            mock_ext = [
                {
                    "key": ext_cids[0],
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Valid process
                        {"field": "processes", "value": "injection_molding", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "explicit"},
                        # Valid cert with SCHEMA R12 edition
                        {"field": "certifications", "value": "iso_9001", "scope": "record",
                         "quote": "We hold ISO 9001:2015 quality certification at our manufacturing facility.",
                         "reason": "explicit"},
                        # Planted bad: Ring 3 process on Ring 1 org -> must drop!
                        {"field": "processes", "value": "testing_lab", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "wrong ring"},
                        # Planted bad: invented vocab token -> must drop!
                        {"field": "processes", "value": "mega_extrusion_9000", "scope": "record",
                         "quote": "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts",
                         "reason": "invented"},
                        # Planted bad: quote too short (<20 chars) -> must drop!
                        {"field": "processes", "value": "blow_molding", "scope": "record",
                         "quote": "blow molding", "reason": "short"},
                        # Planted bad: hallucinated quote not on page -> must drop!
                        {"field": "materials", "value": "pvc", "scope": "record",
                         "quote": "We extrude rigid PVC pipe all day long in Akron Ohio",
                         "reason": "hallucinated"},
                    ]})}]}}]},
                },
                {
                    "key": ext_cids[1],
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Already held on ORG-000002 -> must drop!
                        {"field": "processes", "value": "compression_molding", "scope": "record",
                         "quote": "Beta Elastomers Corp manufactures silicone gaskets via compression molding",
                         "reason": "duplicate"},
                        # Valid material
                        {"field": "materials", "value": "silicones", "scope": "record",
                         "quote": "Beta Elastomers Corp manufactures silicone gaskets via compression molding",
                         "reason": "explicit"},
                    ]})}]}}]},
                },
                {
                    "key": ext_cids[2],
                    "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                        # Planted PII: personal email -> must drop!
                        {"field": "processes", "value": "blow_molding", "scope": "record",
                         "quote": "Contact john.smith@acmepolymer.com for custom injection molding quotes today.",
                         "reason": "pii email"},
                        # Planted PII: mobile phone -> must drop!
                        {"field": "processes", "value": "thermoforming_pressure", "scope": "record",
                         "quote": "Call Mob: 330-555-0199 for blow molding engineering support right away.",
                         "reason": "pii phone"},
                    ]})}]}}]},
                },
            ]
            ext_out.write_text("\n".join(json.dumps(x) for x in mock_ext) + "\n", encoding="utf-8")

            # Step 2: ingest-extract
            rc = be.main([
                "--repo-root", str(repo), "ingest-extract",
                "--manifest", str(work / "EXTRACT_MANIFEST.csv"),
                "--batch-output", str(ext_out), "--captures", str(captures),
                "--builder-family", "google", "--builder-model", "gemini-2.5-flash-lite",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            with (work / "CANDIDATES.csv").open(newline="", encoding="utf-8") as fh:
                cands = list(csv.DictReader(fh))
            with (work / "DROPPED_EXTRACT.csv").open(newline="", encoding="utf-8") as fh:
                drops = list(csv.DictReader(fh))
            # Exactly 3 clean candidates survive; all 7 bad/duplicate/PII claims dropped for their exact reasons
            self.assertEqual(len(cands), 3)
            self.assertEqual(len(drops), 7)
            drop_reasons = [r["drop_reason"].split(":")[0] for r in drops]
            self.assertEqual(drop_reasons.count("value_not_in_vocab_for_ring_1"), 2)
            self.assertIn("quote_under_20_chars", drop_reasons)
            self.assertIn("quote_not_in_capture_text", drop_reasons)
            self.assertIn("already_held_on_record", drop_reasons)
            self.assertIn("manual_review_at_sign_in_quote", drop_reasons)
            self.assertIn("manual_review_phone_number_in_quote", drop_reasons)

            # Step 3a: prepare-verify MUST refuse same family (google == google)!
            with self.assertRaises(ValueError):
                be.main([
                    "--repo-root", str(repo), "prepare-verify",
                    "--candidates", str(work / "CANDIDATES.csv"), "--captures", str(captures),
                    "--provider", "gemini", "--reader-family", "gemini", "--model", "gemini-2.5-flash",
                    "--out-dir", str(work),
                ])

            # Step 3b: prepare-verify with OpenAI (cross-family) + 3 planted negatives
            rc = be.main([
                "--repo-root", str(repo), "prepare-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--captures", str(captures),
                "--provider", "openai", "--reader-family", "openai", "--model", "gpt-4o-mini",
                "--min-plants", "3", "--seed", "42", "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)

            with (work / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_rows = list(csv.DictReader(fh))
            self.assertEqual(sum(1 for r in key_rows if r["is_plant"] == "true"), 3)
            self.assertEqual(sum(1 for r in key_rows if r["is_plant"] == "false"), 3)

            # Step 4a: Test stop-line failure when Family B falsely accepts planted negatives!
            bad_vrf = work / "VERIFY_BAD.jsonl"
            bad_lines = [
                {"custom_id": r["item_id"], "response": {"status_code": 200, "body": {"choices": [
                    {"message": {"content": json.dumps({"verdict": "STATED", "reason": "rubber-stamped"})}}
                ]}}}
                for r in key_rows
            ]
            bad_vrf.write_text("\n".join(json.dumps(x) for x in bad_lines) + "\n", encoding="utf-8")
            rc = be.main([
                "--repo-root", str(repo), "score-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--plants-key", str(work / "PLANTS_KEY.csv"),
                "--batch-output", str(bad_vrf), "--captures", str(captures),
                "--reader-family", "openai", "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 2)
            self.assertFalse((work / "ADMITTED.csv").exists())

            # Step 4b: Good verifier catches all 3 plants (0/3 FAR), admits 2 real, escalates 1
            good_vrf = work / "VERIFY_GOOD.jsonl"
            real_seen = 0
            good_lines = []
            with (work / "CANDIDATES.csv").open(newline="", encoding="utf-8") as fh:
                quotes = {r["candidate_id"]: r["quote"] for r in csv.DictReader(fh)}
            for r in key_rows:
                if r["is_plant"] == "true":
                    v = "NOT_STATED"
                else:
                    real_seen += 1
                    v = "IMPLIED" if real_seen == 3 else "STATED"
                good_lines.append({
                    "custom_id": r["item_id"],
                    "response": {"status_code": 200, "body": {"choices": [
                        {"message": {"content": json.dumps({"verdict": v, "quote": quotes.get(r["candidate_id"], ""), "reason": "checked"})}}
                    ]}},
                })
            good_vrf.write_text("\n".join(json.dumps(x) for x in good_lines) + "\n", encoding="utf-8")
            rc = be.main([
                "--repo-root", str(repo), "score-verify",
                "--candidates", str(work / "CANDIDATES.csv"), "--plants-key", str(work / "PLANTS_KEY.csv"),
                "--batch-output", str(good_vrf), "--captures", str(captures),
                "--reader-family", "openai", "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25",
                "--out-dir", str(work),
            ])
            self.assertEqual(rc, 0)
            self.assertTrue((work / "ADMITTED.csv").is_file())
            scorecard = json.loads((work / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(scorecard["gate_status"], "PASS")
            self.assertEqual(scorecard["admitted_count"], 2)
            self.assertEqual(scorecard["escalate_count"], 1)
            self.assertEqual(scorecard["plants_false_accept"], 0)

            # Step 5: Dry-run plan + apply via packet_integrator.py
            rc = pi.main([
                "--repo-root", str(repo), "plan",
                "--packet-dir", str(work), "--captures", str(captures),
                "--task-folder", "pilot-batch-2026-12-25",
                "--label", "antigravity pilot-batch-2026-12-25",
                "--builder-family", "google", "--observed-date", "2026-12-25",
            ])
            self.assertEqual(rc, 0)
            self.assertFalse((repo / "tasks" / "pilot-batch-2026-12-25").exists())

            rc = pi.main([
                "--repo-root", str(repo), "apply",
                "--packet-dir", str(work), "--captures", str(captures),
                "--task-folder", "pilot-batch-2026-12-25",
                "--label", "antigravity pilot-batch-2026-12-25",
                "--builder-family", "google", "--observed-date", "2026-12-25",
            ])
            self.assertEqual(rc, 0)
            self.assertEqual(value_basis.main(["--tree", str(repo), "--check"]), 0, "apply left data/value_basis.csv out of date (V-69)")

            # The batch is one facts file; the ids are made from the facts
            task_dir = repo / "tasks" / "pilot-batch-2026-12-25"
            with (task_dir / "BINDING_PROOF.csv").open(newline="", encoding="utf-8") as fh:
                proofs = list(csv.DictReader(fh))
            made = facts.load({k: v for k, v in facts.texts(repo).items() if "pilot-batch" in k})
            self.assertEqual([(f["_id"], f["archive_ref"].count("id_/")) for f in made], [(p["evidence_id"], 0) for p in proofs])
            self.assertEqual((len(made), made[0]["_id"][:4]), (2, "FCT-"))

            # Step 6: packet_integrator verify passes with exact byte replay
            self.assertEqual(pi.verify_task_dir(task_dir, captures, repo_root=repo), [])

            # Step 7: Cross-check directly with check_evidence_binding.proof_problem()!
            ev_rows = {}
            with (repo / "data" / "evidence_organizations_OH.csv").open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    ev_rows[r["evidence_id"]] = r
            arch_rows = {}
            with (repo / "data" / "archive_links.csv").open(newline="", encoding="utf-8") as fh:
                for r in csv.DictReader(fh):
                    arch_rows[r["evidence_id"]] = r
            with (repo / "data" / "organizations_OH.csv").open(newline="", encoding="utf-8") as fh:
                orgs_list = list(csv.DictReader(fh))
            idx = ceb.Index([], orgs_list)
            cap_by_url = {
                "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/": SAMPLE_HTML_ACME,
                "https://web.archive.org/web/20261221120000id_/https://betaelastomers.com/about/": SAMPLE_HTML_BETA,
            }
            for pr in proofs:
                ev = ev_rows[pr["evidence_id"]]
                prob = ceb.proof_problem(
                    pr, ev, idx, idx, arch_rows.get(pr["evidence_id"]),
                    ceb.proof_date("2026-12-25"), "google", lambda u: cap_by_url[u],
                )
                self.assertEqual(prob, "", f"check_evidence_binding.proof_problem failed: {prob}")

            # Step 8: Planted tamper tests on verify_task_dir (must catch every defect!)
            # 8a: Tamper quote_offset in BINDING_PROOF.csv
            orig_proof_bytes = (task_dir / "BINDING_PROOF.csv").read_bytes()
            tampered_proofs = [dict(p) for p in proofs]
            tampered_proofs[0]["quote_offset"] = str(int(tampered_proofs[0]["quote_offset"]) + 1)
            pi.write_csv_atomic(task_dir / "BINDING_PROOF.csv", tampered_proofs, ceb.PROOF_COLS)
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("quote mismatch" in e for e in errs), errs)
            (task_dir / "BINDING_PROOF.csv").write_bytes(orig_proof_bytes)

            # 8b: Tamper INPUTS.sha256 target file
            orig_spec = (task_dir / "PACKET_SPEC.json").read_bytes()
            (task_dir / "PACKET_SPEC.json").write_bytes(orig_spec + b" ")
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("digest mismatch" in e for e in errs), errs)
            (task_dir / "PACKET_SPEC.json").write_bytes(orig_spec)

            # 8d: proof and claims cut to their headers, or short of one row, alone or together, never pass
            orig_claims = (task_dir / "CLAIMS_CHECKED.csv").read_bytes()
            for keep in (1, 2):
                for names in (("BINDING_PROOF.csv", "CLAIMS_CHECKED.csv"), ("BINDING_PROOF.csv",), ("CLAIMS_CHECKED.csv",)):
                    for name in names:
                        (task_dir / name).write_bytes(b"".join((task_dir / name).read_bytes().splitlines(True)[:keep]))
                    errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
                    self.assertTrue(any("rows that" in e for e in errs), (keep, names, errs))
                    (task_dir / "BINDING_PROOF.csv").write_bytes(orig_proof_bytes)
                    (task_dir / "CLAIMS_CHECKED.csv").write_bytes(orig_claims)
            orig_inputs = (task_dir / "INPUTS.sha256").read_bytes()
            (task_dir / "INPUTS.sha256").write_bytes(b"".join(ln for ln in orig_inputs.splitlines(True) if b"ADMITTED" not in ln))
            self.assertTrue(any("does not list ADMITTED.csv" in e for e in pi.verify_task_dir(task_dir, captures, repo_root=repo)))
            (task_dir / "INPUTS.sha256").write_bytes(orig_inputs)
            self.assertEqual(pi.verify_task_dir(task_dir, captures, repo_root=repo), [])

            # 8e: a second row with a packet row's evidence id, before or after it, with other text -> caught
            shard = repo / "data" / "evidence_organizations_OH.csv"
            orig_shard = shard.read_bytes()
            lines = orig_shard.splitlines(True)
            at = next(i for i, ln in enumerate(lines) if ln.startswith(proofs[0]["evidence_id"].encode()))
            for spot in (at, at + 1):
                shard.write_bytes(b"".join(lines[:spot] + [lines[at].replace(b"molding", b"casting")] + lines[spot:]))
                self.assertTrue(any("stands twice" in e for e in pi.verify_task_dir(task_dir, captures, repo_root=repo)), spot)
            shard.write_bytes(lines[0] + b"".join(lines[1:]) + lines[at].replace(proofs[0]["evidence_id"].encode(), b"FCT-000000000777"))
            self.assertTrue(any("data/ holds 3" in e for e in pi.verify_task_dir(task_dir, captures, repo_root=repo)))
            shard.write_bytes(orig_shard)

            # 8f: claims or reads that say something else than the packet -> caught
            (task_dir / "CLAIMS_CHECKED.csv").write_bytes(orig_claims.replace(b"corrected", b""))
            self.assertTrue(any("is not the row in data/" in e for e in pi.verify_task_dir(task_dir, captures, repo_root=repo)))
            (task_dir / "CLAIMS_CHECKED.csv").write_bytes(orig_claims)
            def other_claim(raw):  # a sound VERIFIED read, but of another value
                rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
                for r in rows:
                    r["value"] = "blow_molding"
                    r["claim_digest"] = be.claim_digest(*(r[c] for c in ("record_table", "record_id", "field", "value", "capture_sha256", "quote")))
                out = io.StringIO()
                w = csv.DictWriter(out, be.READ_COLS, lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
                return out.getvalue().encode("utf-8")
            def cells(change):  # rewrite each parsed row
                def rewrite(raw):
                    rows = list(csv.DictReader(io.StringIO(raw.decode("utf-8"))))
                    cols = list(rows[0])
                    out = io.StringIO()
                    w = csv.DictWriter(out, cols, lineterminator="\n")
                    w.writeheader()
                    w.writerows(change(rows))
                    return out.getvalue().encode("utf-8")
                return rewrite
            for name, change in (("READS.csv", lambda b: b.splitlines(True)[0]), ("READS.csv", other_claim), ("ADMITTED.csv", lambda b: b.replace(b",google,", b",xai,")),
                                 ("READS.csv", cells(lambda rows: rows + [dict(rows[0], candidate_id="CND-000099")])),
                                 ("READS.csv", cells(lambda rows: [dict(rows[0], batch_id="0" * 12), *rows[1:]])),
                                 ("SCORECARD.json", lambda b: b.replace(b'"PASS"', b'"HOLD_BATCH"')),
                                 ("SCORECARD.json", lambda b: re.sub(rb'"batch_id": "[0-9a-f]{12}"', b'"batch_id": "000000000000"', b))):
                before = (task_dir / name).read_bytes()
                (task_dir / name).write_bytes(change(before))
                (task_dir / "INPUTS.sha256").write_bytes(orig_inputs.replace(hashlib.sha256(before).hexdigest().encode(), hashlib.sha256(change(before)).hexdigest().encode()))
                errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
                self.assertTrue(errs and not any("digest" in e for e in errs), (name, errs))
                (task_dir / name).write_bytes(before)
            for swap in ((b"/capabilities/", b"/elsewhere/"), (b",2026-12-20,", b",2026-12-19,")):  # the same change in the packet and in the reads
                before = {name: (task_dir / name).read_bytes() for name in ("ADMITTED.csv", "READS.csv")}
                sums = orig_inputs
                for name, raw in before.items():
                    self.assertIn(swap[0], raw)
                    (task_dir / name).write_bytes(raw.replace(*swap))
                    sums = sums.replace(hashlib.sha256(raw).hexdigest().encode(), hashlib.sha256(raw.replace(*swap)).hexdigest().encode())
                (task_dir / "INPUTS.sha256").write_bytes(sums)
                self.assertIn("are not applied as declared", str(pi.verify_task_dir(task_dir, captures, repo_root=repo)), swap)
                for name, raw in before.items():
                    (task_dir / name).write_bytes(raw)
            (task_dir / "INPUTS.sha256").write_bytes(orig_inputs)
            self.assertEqual(pi.verify_task_dir(task_dir, captures, repo_root=repo), [])

            # 8c: Tamper reader_family to collide with builder_family
            tampered_proofs = [dict(p) for p in proofs]
            tampered_proofs[0]["reader_family"] = "google"
            pi.write_csv_atomic(task_dir / "BINDING_PROOF.csv", tampered_proofs, ceb.PROOF_COLS)
            errs = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("distinct known families" in e for e in errs), errs)
            (task_dir / "BINDING_PROOF.csv").write_bytes(orig_proof_bytes)

    def test_integrator_planted_defects_archive_and_cap(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            work = base / "work"
            work.mkdir()
            sha_acme = write_capture(captures, SAMPLE_HTML_ACME)
            text = ceb.capture_text(SAMPLE_HTML_ACME)
            quote = "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts"
            offset = text.index(quote)

            def write_pair(cap_url: str, cap_date: str, url: str = "https://acmepolymer.com/capabilities/"):
                cand = {
                    "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                    "org_id": "ORG-000001", "field": "processes", "value": "injection_molding",
                    "scope": "record", "url": url, "capture": cap_url, "capture_date": cap_date,
                    "capture_sha256": sha_acme, "quote_offset": str(offset), "quote": quote,
                    "builder_family": "google", "builder_model": "gemini-2.5-flash", "extract_reason": "ok",
                }
                read = {
                    "candidate_id": "CND-000001",
                    "batch_id": be.batch_digest([cand]),
                    "claim_digest": be.claim_digest("organizations", "ORG-000001", "processes", "injection_molding", sha_acme, quote),
                    "record_table": "organizations", "record_id": "ORG-000001",
                    "field": "processes", "value": "injection_molding", "url": url, "capture": cap_url,
                    "capture_date": cap_date, "capture_sha256": sha_acme, "quote_offset": str(offset),
                    "quote": quote, "verdict": "VERIFIED", "raw_verdict": "STATED",
                    "reader_family": "openai", "reader_model": "gpt-4o-mini",
                    "reader_date": "2026-12-25", "reader_reason": "ok",
                }
                pi.write_csv_atomic(work / "ADMITTED.csv", [cand], be.CANDIDATE_COLS)
                pi.write_csv_atomic(work / "READS.csv", [read], be.READ_COLS)

            # Defect 1: Wayback capture older than 2 years -> rejected
            write_pair("https://web.archive.org/web/20231201120000id_/https://acmepolymer.com/capabilities/", "2023-12-01")
            with self.assertRaisesRegex(ValueError, "2-year window"):
                pi.build_plan(work, captures, "t-old", "antigravity t-old", "2026-12-25", "google", repo_root=repo)

            # Defect 2: Wayback capture missing id_ -> rejected
            write_pair("https://web.archive.org/web/20261220120000/https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "id_ form"):
                pi.build_plan(work, captures, "t-noid", "antigravity t-noid", "2026-12-25", "google", repo_root=repo)

            # Defect 3: Non-Wayback capture -> rejected
            write_pair("https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "non-Wayback"):
                pi.build_plan(work, captures, "t-live", "antigravity t-live", "2026-12-25", "google", repo_root=repo)

            # Defect 4: Off-domain URL -> rejected
            write_pair("https://web.archive.org/web/20261220120000id_/https://evil.example/capabilities/",
                       "2026-12-20", url="https://evil.example/capabilities/")
            with self.assertRaisesRegex(ValueError, "outside organization domain"):
                pi.build_plan(work, captures, "t-dom", "antigravity t-dom", "2026-12-25", "google", repo_root=repo)

            # Defect 4b: the packet and the command name different builders -> rejected
            write_pair("https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "built this row"):
                pi.build_plan(work, captures, "t-who", "antigravity t-who", "2026-12-25", "anthropic", repo_root=repo)

            # Defect 5: Over PR size cap (>1000) -> rejected
            write_pair("https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/capabilities/", "2026-12-20")
            with self.assertRaisesRegex(ValueError, "chunk_size"):
                pi.build_plan(work, captures, "t-cap", "antigravity t-cap", "2026-12-25", "google",
                              repo_root=repo, chunk_size=1001)

    def test_blocker1_cross_batch_approval_spoofing_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            html_a = b"<!doctype html><html><body><main><p>Our Akron plant specializes in custom injection molding of polypropylene parts.</p></main></body></html>"
            html_b = b"<!doctype html><html><body><main><p>Our plant makes polypropylene parts by injection molding and serves automotive customers.</p></main></body></html>"
            sha_a = write_capture(captures, html_a)
            sha_b = write_capture(captures, html_b)
            qa = "Our Akron plant specializes in custom injection molding of polypropylene parts."
            qb = "Our plant makes polypropylene parts by injection molding and serves automotive customers."
            wa, wb, sa, sb, sb_key_a = base / "ba", base / "bb", base / "sa", base / "sb", base / "sb_ka"
            for d in (wa, wb, sa, sb, sb_key_a):
                d.mkdir()
            cands_a = [{
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "processes", "value": "injection_molding", "scope": "record",
                "url": "https://acmepolymer.com/a/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/a/",
                "capture_date": "2026-12-20", "capture_sha256": sha_a,
                "quote_offset": str(ceb.capture_text(html_a).index(qa)), "quote": qa,
                "builder_family": "google", "builder_model": "gemini-2.5-flash-lite", "extract_reason": "ok",
            }]
            cands_b = [{
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "materials", "value": "pvc", "scope": "record",
                "url": "https://acmepolymer.com/b/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/b/",
                "capture_date": "2026-12-20", "capture_sha256": sha_b,
                "quote_offset": str(ceb.capture_text(html_b).index(qb)), "quote": qb,
                "builder_family": "google", "builder_model": "gemini-2.5-flash-lite", "extract_reason": "false_pvc",
            }]
            pi.write_csv_atomic(wa / "CANDIDATES.csv", cands_a, be.CANDIDATE_COLS)
            pi.write_csv_atomic(wb / "CANDIDATES.csv", cands_b, be.CANDIDATE_COLS)
            # Same seed & same batch size must still get distinct batch IDs and item IDs.
            be.main(["--repo-root", str(repo), "prepare-verify", "--candidates", str(wa / "CANDIDATES.csv"),
                     "--captures", str(captures), "--provider", "openai", "--reader-family", "openai",
                     "--model", "gpt-4o-mini", "--min-plants", "3", "--seed", "77", "--out-dir", str(wa)])
            be.main(["--repo-root", str(repo), "prepare-verify", "--candidates", str(wb / "CANDIDATES.csv"),
                     "--captures", str(captures), "--provider", "openai", "--reader-family", "openai",
                     "--model", "gpt-4o-mini", "--min-plants", "3", "--seed", "77", "--out-dir", str(wb)])
            with (wa / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_a = list(csv.DictReader(fh))
            with (wb / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_b = list(csv.DictReader(fh))
            self.assertNotEqual(key_a[0]["batch_id"], key_b[0]["batch_id"])
            self.assertTrue(set(r["item_id"] for r in key_a).isdisjoint(r["item_id"] for r in key_b))

            out_a = wa / "OUT_A.jsonl"
            out_a.write_text("\n".join(json.dumps({
                "custom_id": r["item_id"],
                "response": {"status_code": 200, "body": {"choices": [{"message": {
                    "content": json.dumps({"verdict": "NOT_STATED" if r["is_plant"] == "true" else "STATED", "quote": qa, "reason": "ok"})
                }}]}},
            }) for r in key_a) + "\n", encoding="utf-8")

            # Spoof 1a: Batch A output scored against Batch B key & claims (false PVC) -> HOLD_BATCH
            rc_1a = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(wb / "CANDIDATES.csv"),
                             "--plants-key", str(wb / "PLANTS_KEY.csv"), "--batch-output", str(out_a),
                             "--captures", str(captures), "--reader-family", "openai",
                             "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(sb)])
            self.assertEqual(rc_1a, 2)
            self.assertFalse((sb / "ADMITTED.csv").exists())
            sc_1a = json.loads((sb / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(sc_1a["gate_status"], "HOLD_BATCH")
            self.assertEqual(sc_1a["admitted_count"], 0)

            # Spoof 1b: Batch B candidates scored with Batch A key -> HOLD_BATCH
            rc_1b = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(wb / "CANDIDATES.csv"),
                             "--plants-key", str(wa / "PLANTS_KEY.csv"), "--batch-output", str(out_a),
                             "--captures", str(captures), "--reader-family", "openai",
                             "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(sb_key_a)])
            self.assertEqual(rc_1b, 2)
            self.assertFalse((sb_key_a / "ADMITTED.csv").exists())
            sc_1b = json.loads((sb_key_a / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(sc_1b["gate_status"], "HOLD_BATCH")
            self.assertEqual(sc_1b["admitted_count"], 0)

            # Passing control: Batch A output scored against Batch A key & candidates -> PASS
            rc_ok = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(wa / "CANDIDATES.csv"),
                             "--plants-key", str(wa / "PLANTS_KEY.csv"), "--batch-output", str(out_a),
                             "--captures", str(captures), "--reader-family", "openai",
                             "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(sa)])
            self.assertEqual(rc_ok, 0)
            self.assertTrue((sa / "ADMITTED.csv").is_file())

            # Integrator must also refuse tampered claim_digest in READS.csv
            with (sa / "READS.csv").open(newline="", encoding="utf-8") as fh:
                reads_a = list(csv.DictReader(fh))
            reads_a[0]["claim_digest"] = "0" * 12
            pi.write_csv_atomic(sa / "READS.csv", reads_a, be.READ_COLS)
            with self.assertRaisesRegex(ValueError, "claim_digest mismatch"):
                pi.build_plan(sa, captures, "t-bad-cd", "antigravity t-bad-cd", "2026-12-25", "google", repo_root=repo)

    def test_blocker2_schema_r12_certification_edition(self):
        # Unit checks: bare standards rejected, superseded rejected, current editions accepted
        self.assertIn("cert_missing_edition_r12", be.check_certification_edition("iso_9001", "We hold ISO 9001 quality certification."))
        self.assertIn("cert_superseded_edition_r3c", be.check_certification_edition("iso_9001", "Certified to ISO 9001:2008 standards."))
        for val, good_q in [
            ("iso_9001", "We hold ISO 9001:2015 quality certification."),
            ("iso_14001", "Certified under ISO 14001:2015 environmental management."),
            ("iso_13485", "Medical facility holds ISO 13485:2016 certification."),
            ("iso_17025", "Accredited to ISO/IEC 17025:2017 testing standard."),
            ("iso_45001", "Plant operates under ISO 45001:2018 safety."),
            ("iatf_16949", "Automotive plant certified to IATF 16949:2016."),
            ("as9100", "Aerospace supplier certified to AS9100D quality."),
        ]:
            self.assertEqual(be.check_certification_edition(val, good_q), "", (val, good_q))

        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            bare_html = b"<!doctype html><html><body><main><p>We hold ISO 9001 quality certification at our manufacturing facility.</p></main></body></html>"
            sha_bare = write_capture(captures, bare_html)
            bare_quote = "We hold ISO 9001 quality certification at our manufacturing facility."
            bare_off = ceb.capture_text(bare_html).index(bare_quote)
            frame = base / "f.csv"
            pi.write_csv_atomic(frame, [{
                "record_table": "organizations", "record_id": "ORG-000001",
                "url": "https://acmepolymer.com/cert/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/cert/",
                "capture_date": "2026-12-20", "capture_sha256": sha_bare,
            }], ["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])
            we = base / "ext"
            we.mkdir()
            be.main(["--repo-root", str(repo), "prepare-extract", "--frame", str(frame),
                     "--captures", str(captures), "--provider", "gemini", "--model", "gemini-2.5-flash-lite", "--out-dir", str(we)])
            with (we / "EXTRACT_MANIFEST.csv").open(newline="", encoding="utf-8") as fh:
                cid = list(csv.DictReader(fh))[0]["custom_id"]
            (we / "EO.jsonl").write_text(json.dumps({
                "key": cid,
                "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                    {"field": "certifications", "value": "iso_9001", "scope": "record", "quote": bare_quote, "reason": "bare"},
                ]})}]}}]},
            }) + "\n", encoding="utf-8")
            be.main(["--repo-root", str(repo), "ingest-extract", "--manifest", str(we / "EXTRACT_MANIFEST.csv"),
                     "--batch-output", str(we / "EO.jsonl"), "--captures", str(captures),
                     "--builder-family", "google", "--builder-model", "gemini-2.5-flash-lite", "--out-dir", str(we)])
            with (we / "CANDIDATES.csv").open(newline="", encoding="utf-8") as fh:
                self.assertEqual(len(list(csv.DictReader(fh))), 0)
            with (we / "DROPPED_EXTRACT.csv").open(newline="", encoding="utf-8") as fh:
                drops = list(csv.DictReader(fh))
            self.assertEqual(drops[0]["drop_reason"], "cert_missing_edition_r12:iso_9001")

            # Also prove packet_integrator.build_plan (plan/apply) rejects bare ISO 9001 even if pre-filter bypassed
            wp = base / "pkt"
            wp.mkdir()
            cand = {
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "certifications", "value": "iso_9001", "scope": "record",
                "url": "https://acmepolymer.com/cert/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/cert/",
                "capture_date": "2026-12-20", "capture_sha256": sha_bare,
                "quote_offset": str(bare_off), "quote": bare_quote,
                "builder_family": "google", "builder_model": "g", "extract_reason": "bare",
            }
            read = {
                "candidate_id": "CND-000001",
                "batch_id": be.batch_digest([cand]),
                "claim_digest": be.claim_digest("organizations", "ORG-000001", "certifications", "iso_9001", sha_bare, bare_quote),
                "record_table": "organizations", "record_id": "ORG-000001",
                "field": "certifications", "value": "iso_9001",
                "url": "https://acmepolymer.com/cert/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/cert/",
                "capture_date": "2026-12-20", "capture_sha256": sha_bare,
                "quote_offset": str(bare_off), "quote": bare_quote,
                "verdict": "VERIFIED", "raw_verdict": "STATED",
                "reader_family": "openai", "reader_model": "o", "reader_date": "2026-12-25", "reader_reason": "ok",
            }
            pi.write_csv_atomic(wp / "ADMITTED.csv", [cand], be.CANDIDATE_COLS)
            pi.write_csv_atomic(wp / "READS.csv", [read], be.READ_COLS)
            with self.assertRaisesRegex(ValueError, "cert_missing_edition_r12:iso_9001"):
                pi.build_plan(wp, captures, "t-r12", "antigravity t-r12", "2026-12-25", "google", repo_root=repo)

    def test_blocker3_unanswered_planted_negatives_hold_batch(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            sha = write_capture(captures, SAMPLE_HTML_ACME)
            q = "Our Akron plant specializes in custom injection molding and blow molding of polypropylene parts"
            w, s_bad, s_ok = base / "w", base / "s_bad", base / "s_ok"
            for d in (w, s_bad, s_ok):
                d.mkdir()
            cands = [{
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "processes", "value": "injection_molding", "scope": "record",
                "url": "https://acmepolymer.com/a/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/a/",
                "capture_date": "2026-12-20", "capture_sha256": sha,
                "quote_offset": str(ceb.capture_text(SAMPLE_HTML_ACME).index(q)), "quote": q,
                "builder_family": "google", "builder_model": "g", "extract_reason": "ok",
            }]
            pi.write_csv_atomic(w / "CANDIDATES.csv", cands, be.CANDIDATE_COLS)
            be.main(["--repo-root", str(repo), "prepare-verify", "--candidates", str(w / "CANDIDATES.csv"),
                     "--captures", str(captures), "--provider", "openai", "--reader-family", "openai",
                     "--model", "gpt-4o-mini", "--min-plants", "3", "--out-dir", str(w)])
            with (w / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_rows = list(csv.DictReader(fh))
            skip = {r["item_id"] for r in key_rows if r["is_plant"] == "true"}
            skip = set(sorted(skip)[:2])
            partial = [
                {"custom_id": r["item_id"], "response": {"status_code": 200, "body": {"choices": [{"message": {
                    "content": json.dumps({"verdict": "NOT_STATED" if r["is_plant"] == "true" else "STATED", "quote": q, "reason": "ok"})
                }}]}}}
                for r in key_rows if r["item_id"] not in skip
            ]
            (w / "PARTIAL.jsonl").write_text("\n".join(json.dumps(x) for x in partial) + "\n", encoding="utf-8")
            rc_bad = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(w / "CANDIDATES.csv"),
                              "--plants-key", str(w / "PLANTS_KEY.csv"), "--batch-output", str(w / "PARTIAL.jsonl"),
                              "--captures", str(captures), "--reader-family", "openai",
                              "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(s_bad)])
            self.assertEqual(rc_bad, 2)
            self.assertFalse((s_bad / "ADMITTED.csv").exists())
            sc = json.loads((s_bad / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(sc["gate_status"], "HOLD_BATCH")
            self.assertEqual(sc["plants_missing"], 2)
            self.assertEqual(sc["admitted_count"], 0)

            # Passing control: all 3 plants answered and rejected
            full = [
                {"custom_id": r["item_id"], "response": {"status_code": 200, "body": {"choices": [{"message": {
                    "content": json.dumps({"verdict": "NOT_STATED" if r["is_plant"] == "true" else "STATED", "quote": q, "reason": "ok"})
                }}]}}}
                for r in key_rows
            ]
            (w / "FULL.jsonl").write_text("\n".join(json.dumps(x) for x in full) + "\n", encoding="utf-8")
            rc_ok = be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(w / "CANDIDATES.csv"),
                             "--plants-key", str(w / "PLANTS_KEY.csv"), "--batch-output", str(w / "FULL.jsonl"),
                             "--captures", str(captures), "--reader-family", "openai",
                             "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(s_ok)])
            self.assertEqual(rc_ok, 0)
            self.assertTrue((s_ok / "ADMITTED.csv").is_file())

    def test_blocker4_privacy_guard_variants_and_controls(self):
        phone_hold_samples = [
            # R3 two-word and glued/punctuation label gaps
            "For custom injection molding call Jane Doe, cell phone number: 330-555-0142",
            "For custom injection molding call Jane Doe, mobile phone number 330-555-0142",
            "For custom injection molding call Jane Doe, direct dial number: 330-555-0142",
            "For custom injection molding call Jane Doe, direct phone number 330-555-0142",
            "For custom injection molding call Jane Doe, direct line number: 330-555-0142",
            "For custom injection molding call Jane Doe, cellphone 330-555-0142",
            "For custom injection molding call Jane Doe, cell #: 330-555-0142",
            # Prior R1/R2 forms
            "Call Jane Doe at 330-555-0199 (cell) for injection molding",
            "Call Jane Doe direct at 330-555-0199 for molding quotes",
            "Call Jane Doe on her cellular 330-555-0142 for quotes",
            "Call Bob at (330) 555-0199 mobile for quotes",
            # Grouped, plain digits, slash, Unicode dashes, NBSP, switchboard, fax, toll-free, ext
            "For custom injection molding call our main office at 330-555-0100.",
            "Fax: 330-555-0101 for custom injection molding RFQs.",
            "Call toll-free 1-800-555-0199 for polypropylene parts.",
            # Toll-free numbers spelled in letters (made up)
            "Call 1-800-PLASTIC for polypropylene parts.",
            "Call 1-800-plastic for polypropylene parts.",
            "Call 1.888.Go.Resin today for polypropylene parts.",
            "Call 1 (800) 555-MOLD for polypropylene parts.",
            "Call 1 800 PLASTICS for polypropylene parts.",
            "Polypropylene parts: 877-4-RESINS",
            "Polypropylene parts: (866) MOLD-PRO",
            *(f"Polypropylene parts: {n}" for n in (
                "800-Plastic", "800-plastic", "877-4-Resins", "(866) Mold-Pro", "(800) 555-mold", "888-Resinco", "1-800-Fast Mix",
                "1-800-fast mix", "1 800 plastic", "1 (800) Fast Mix", "1800-PLASTIC", "1800-plastic", "1800PLASTIC", "1800-555-MOLD",
                "800 - PLASTIC", "(800) - PLASTIC", "800- PLASTIC", "800/PLASTIC", "1-800-(PLASTIC)", "1-800-Go/Resin")),
            "Reach our plant at +1 (330) 555-0142 for quotes.",
            "Reach our plant at 330-5550142 for quotes.",
            "Call 3305550142 for custom injection molding quotes.",
            "Call 13305550142 for custom injection molding quotes.",
            "Call 330/555/0142 for custom injection molding quotes.",
            "Call 330\u2013555\u20130142 for custom injection molding quotes.",
            "Call 330\u2014555\u20140142 for custom injection molding quotes.",
            "Call 330\u2011555\u20110142 for custom injection molding quotes.",
            "Call 330\u2212555\u22120142 for custom injection molding quotes.",
            "Call 330\u00a0555\u00a00142 for custom injection molding quotes.",
            "Call 330\u202f555\u202f0142 for custom injection molding quotes.",
            "For custom injection molding call our line 330-555-0142 x441",
            "For custom injection molding call our line 330-555-0142 ext. 441",
            # Other countries, and local numbers with no area code
            "Call Jane Doe, mobile: +44 7700 900142 for quotes",
            "Call Jane Doe, mobile: +49 171 5550142 for quotes",
            "Reach our plant at +44 (0)20 7946 0142 for quotes.",
            "Reach our plant at +33 1 99 00 01 42 or online.",
            "Reach our plant at +86-21-5550-0142 for quotes.",
            "Call Jane Doe, cell phone: 555-0142",
            "Call Jane Doe, mobile: 555 0142",
            "Direct line for quotes 555.0142",
            "Mobile 07700 900142 for quotes",
            # A missing bracket, a missing first separator, and unusual separators
            "Call (330 555-0142 for custom injection molding quotes.",
            "Call 330) 555-0142 for custom injection molding quotes.",
            "Call 330555-0142 for custom injection molding quotes.",
            "Reach us: 330\u00b7555\u00b70142",
            "Reach us: 330 \u2022 555 \u2022 0142",
            "Reach us: 330|555|0142 or 330_555_0142",
            "Reach us: 330\u200b-555\u200b-0142",
        ]
        for s in phone_hold_samples:
            self.assertEqual(be.check_quote_privacy(s), "manual_review_phone_number_in_quote", f"Expected manual review hold for: {s!r}")
            masked = be.mask_pii(s)
            self.assertNotIn("0142", masked, masked)
            self.assertNotIn("0100", masked, masked)
            self.assertNotIn("0101", masked, masked)
            self.assertNotIn("0199", masked, masked)
            self.assertNotIn("x441", masked, masked)
            self.assertIn("[redacted-phone]", masked, masked)

        self.assertEqual(
            be.check_quote_privacy("Reach our engineering desk at ext. 4412 for details"),
            "manual_review_phone_extension_in_quote",
        )
        # Disguised emails remain hard privacy rejections
        for s in (
            "Email jdoe (at) acme.com for polymer quotes",
            "Email jdoe at acme dot com for polymer quotes",
            "EMAIL JDOE (AT) ACME (DOT) COM for details",
        ):
            why = be.check_quote_privacy(s)
            self.assertTrue(why and not why.startswith("manual_review_"), f"Expected privacy block for {s!r}, got {why!r}")

        # Clean phone-free quotes, dimensions, 12-digit registry IDs, EIN, ZIP+4, dates pass
        clean_quote = "Our Akron plant specializes in custom injection molding of polypropylene parts."
        for s in (
            clean_quote,
            "Our press handles 400 x 600 mm molds at 330 tons.",
            "EPA FRS registry ID 110000388633 at our Akron plant.",
            "Registered under EIN 12-3456789 in Akron, OH 44308-1234.",
            "Updated 2026-12-26 for ISO 9001:2015 molding operations.",
            "Fuel cell housings and direct sales to automotive OEMs.",
            "Our office opened in 1987 with 42 people and 12 presses.",
            "Direct extrusion of 3 to 48 inch pipe at +/- 0.005 in.",
            "Cell cast acrylic sheet, 48 x 96 in, 0.118 to 4.000 thick.",
            "Call for quotes on 1,000 to 250,000 parts a year.",
        ):
            self.assertEqual(be.check_quote_privacy(s), "", f"Unexpected hold on clean quote: {s!r}")
        self.assertIn("110000388633", be.mask_pii("EPA FRS registry ID 110000388633 at our Akron plant."))

        # End-to-end pipeline enforcement: ingest-extract, score-verify, plan/apply, verify
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)
            bad_quote_2w = "For custom injection molding of polypropylene parts call Jane Doe, cell phone number: 330-555-0142"
            bad_quote_sw = "For custom injection molding of polypropylene parts call our main office at 330-555-0100."
            bad_quote_ext = "For custom injection molding of polypropylene parts call our line 330-555-0142 x441"
            bad_quote_nbsp = "For custom injection molding of polypropylene parts call 330\u00a0555\u20130143."
            html = (
                f"<!doctype html><html><body><main>"
                f"<p>{bad_quote_2w}</p><p>{bad_quote_sw}</p><p>{bad_quote_ext}</p>"
                f"<p>{bad_quote_nbsp}</p><p>{clean_quote}</p>"
                f"</main></body></html>"
            ).encode("utf-8")
            sha = write_capture(captures, html)
            page_text = ceb.capture_text(html)
            frame = base / "f.csv"
            pi.write_csv_atomic(frame, [{
                "record_table": "organizations", "record_id": "ORG-000001",
                "url": "https://acmepolymer.com/contact/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                "capture_date": "2026-12-20", "capture_sha256": sha,
            }], ["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])

            # 1. ingest-extract holds all four phone-shaped quotes with masked diagnostics + trace identity
            we = base / "ext"
            we.mkdir()
            be.main(["--repo-root", str(repo), "prepare-extract", "--frame", str(frame),
                     "--captures", str(captures), "--provider", "gemini", "--model", "gemini-2.5-flash-lite",
                     "--out-dir", str(we)])
            with (we / "EXTRACT_MANIFEST.csv").open(newline="", encoding="utf-8") as fh:
                ext_cid = list(csv.DictReader(fh))[0]["custom_id"]
            (we / "EO.jsonl").write_text(json.dumps({
                "key": ext_cid,
                "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                    {"field": "processes", "value": "blow_molding", "scope": "record", "quote": bad_quote_2w, "reason": "2w"},
                    {"field": "processes", "value": "extrusion_profile", "scope": "record", "quote": bad_quote_sw, "reason": "sw"},
                    {"field": "processes", "value": "thermoforming_pressure", "scope": "record", "quote": bad_quote_ext, "reason": "ext"},
                    {"field": "processes", "value": "compression_molding", "scope": "record", "quote": bad_quote_nbsp, "reason": "nbsp"},
                    {"field": "processes", "value": "injection_molding", "scope": "record", "quote": clean_quote, "reason": "ok"},
                ]})}]}}]},
            }) + "\n", encoding="utf-8")
            be.main(["--repo-root", str(repo), "ingest-extract", "--manifest", str(we / "EXTRACT_MANIFEST.csv"),
                     "--batch-output", str(we / "EO.jsonl"), "--captures", str(captures),
                     "--builder-family", "google", "--builder-model", "gemini-2.5-flash-lite", "--out-dir", str(we)])
            with (we / "CANDIDATES.csv").open(newline="", encoding="utf-8") as fh:
                cands = list(csv.DictReader(fh))
            with (we / "DROPPED_EXTRACT.csv").open(newline="", encoding="utf-8") as fh:
                drops = list(csv.DictReader(fh))
            self.assertEqual([c["value"] for c in cands], ["injection_molding"])
            self.assertEqual([d["drop_reason"] for d in drops], ["manual_review_phone_number_in_quote"] * 4)
            self.assertTrue(all(d["custom_id"] == ext_cid and d["record_id"] == "ORG-000001" for d in drops))
            dropped_raw = (we / "DROPPED_EXTRACT.csv").read_text(encoding="utf-8")
            for leaked in ("0142", "0100", "0143", "x441"):
                self.assertNotIn(leaked, dropped_raw)

            # 2. score-verify holds bypassed phone quote as MANUAL_REVIEW (zero digits in HELD.csv/SCORECARD.json)
            wb, sb = base / "wb", base / "sb"
            wb.mkdir()
            sb.mkdir()
            bypass_cand = {
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "processes", "value": "injection_molding", "scope": "record",
                "url": "https://acmepolymer.com/contact/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                "capture_date": "2026-12-20", "capture_sha256": sha,
                "quote_offset": str(page_text.index(bad_quote_2w)), "quote": bad_quote_2w,
                "builder_family": "google", "builder_model": "g", "extract_reason": "bypass",
            }
            pi.write_csv_atomic(wb / "CANDIDATES.csv", [bypass_cand], be.CANDIDATE_COLS)
            be.main(["--repo-root", str(repo), "prepare-verify", "--candidates", str(wb / "CANDIDATES.csv"),
                     "--captures", str(captures), "--provider", "openai", "--reader-family", "openai",
                     "--model", "gpt-4o-mini", "--min-plants", "3", "--out-dir", str(wb)])
            with (wb / "PLANTS_KEY.csv").open(newline="", encoding="utf-8") as fh:
                key_rows = list(csv.DictReader(fh))
            (wb / "OUT.jsonl").write_text("\n".join(json.dumps({
                "custom_id": r["item_id"],
                "response": {"status_code": 200, "body": {"choices": [{"message": {
                    "content": json.dumps({"verdict": "NOT_STATED" if r["is_plant"] == "true" else "STATED",
                                           "reason": "saw 330-555-0142"})
                }}]}},
            }) for r in key_rows) + "\n", encoding="utf-8")
            be.main(["--repo-root", str(repo), "score-verify", "--candidates", str(wb / "CANDIDATES.csv"),
                     "--plants-key", str(wb / "PLANTS_KEY.csv"), "--batch-output", str(wb / "OUT.jsonl"),
                     "--captures", str(captures), "--reader-family", "openai",
                     "--reader-model", "gpt-4o-mini", "--reader-date", "2026-12-25", "--out-dir", str(sb)])
            sc = json.loads((sb / "SCORECARD.json").read_text(encoding="utf-8"))
            self.assertEqual(sc["admitted_count"], 0)
            self.assertEqual(sc["held_count"], 1)
            with (sb / "HELD.csv").open(newline="", encoding="utf-8") as fh:
                held_row = list(csv.DictReader(fh))[0]
            self.assertEqual(held_row["verdict"], "MANUAL_REVIEW")
            self.assertEqual(held_row["reason"], "manual_review_phone_number_in_quote")
            self.assertEqual(held_row["candidate_id"], "CND-000001")
            self.assertEqual(held_row["record_id"], "ORG-000001")
            self.assertNotIn("330-555-0142", (sb / "HELD.csv").read_text(encoding="utf-8"))
            self.assertNotIn("330-555-0142", (sb / "SCORECARD.json").read_text(encoding="utf-8"))

            # 3. packet_integrator.build_plan (plan/apply) holds bypassed phone quote without leaking digits
            wp = base / "pkt_bad"
            wp.mkdir()
            bypass_read = {
                "candidate_id": "CND-000001", "batch_id": be.batch_digest([bypass_cand]),
                "claim_digest": be.claim_digest("organizations", "ORG-000001", "processes", "injection_molding", sha, bad_quote_2w),
                "record_table": "organizations", "record_id": "ORG-000001",
                "field": "processes", "value": "injection_molding",
                "url": "https://acmepolymer.com/contact/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                "capture_date": "2026-12-20", "capture_sha256": sha,
                "quote_offset": str(page_text.index(bad_quote_2w)), "quote": bad_quote_2w,
                "verdict": "VERIFIED", "raw_verdict": "STATED",
                "reader_family": "openai", "reader_model": "o", "reader_date": "2026-12-25", "reader_reason": "ok",
            }
            pi.write_csv_atomic(wp / "ADMITTED.csv", [bypass_cand], be.CANDIDATE_COLS)
            pi.write_csv_atomic(wp / "READS.csv", [bypass_read], be.READ_COLS)
            with self.assertRaises(ValueError) as ctx:
                pi.build_plan(wp, captures, "t-phone", "antigravity t-phone", "2026-12-25", "google", repo_root=repo)
            self.assertIn("held for manual review (manual_review_phone_number_in_quote)", str(ctx.exception))
            self.assertIn("ORG-000001", str(ctx.exception))
            self.assertNotIn("0142", str(ctx.exception))

            # 4. Clean phone-free control passes plan/apply/verify; tampering quote to switchboard phone fails verify
            w_ok = base / "pkt_ok"
            w_ok.mkdir()
            ok_cand = dict(bypass_cand, quote=clean_quote, quote_offset=str(page_text.index(clean_quote)), extract_reason="ok")
            ok_read = dict(
                bypass_read, batch_id=be.batch_digest([ok_cand]),
                claim_digest=be.claim_digest("organizations", "ORG-000001", "processes", "injection_molding", sha, clean_quote),
                quote=clean_quote, quote_offset=str(page_text.index(clean_quote)),
            )
            pi.write_csv_atomic(w_ok / "ADMITTED.csv", [ok_cand], be.CANDIDATE_COLS)
            pi.write_csv_atomic(w_ok / "READS.csv", [ok_read], be.READ_COLS)
            plan_ok = pi.build_plan(w_ok, captures, "t-ok", "antigravity t-ok", "2026-12-25", "google", repo_root=repo)
            task_dir = pi.apply_plan(plan_ok, w_ok, repo_root=repo)
            self.assertEqual(pi.verify_task_dir(task_dir, captures, repo_root=repo), [])
            ev_path = repo / "data" / "evidence_organizations_OH.csv"
            with ev_path.open(newline="", encoding="utf-8") as fh:
                ev_rows = list(csv.DictReader(fh))
            ev_rows[-1]["claim_detail"] = f"Processes: injection_molding (Wayback capture); quote: {bad_quote_sw}"
            pi.write_csv_atomic(ev_path, ev_rows, facts.EVIDENCE)
            verr = pi.verify_task_dir(task_dir, captures, repo_root=repo)
            self.assertTrue(any("held for manual review (manual_review_phone_number_in_quote)" in e for e in verr), verr)
            self.assertFalse(any("0100" in e for e in verr), verr)

    def test_followups_mask_pii_truncation_and_overwrite_refusal(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            repo, captures = make_mini_repo(base)

            # FU1: DROPPED_EXTRACT.csv masks email and phone (and drop_reason omits email)
            sha_pii = write_capture(captures, SAMPLE_HTML_PII)
            pi.write_csv_atomic(base / "f_pii.csv", [{
                "record_table": "organizations", "record_id": "ORG-000001",
                "url": "https://acmepolymer.com/contact/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/contact/",
                "capture_date": "2026-12-20", "capture_sha256": sha_pii,
            }], ["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])
            wp_dir = base / "pii"
            wp_dir.mkdir()
            be.main(["--repo-root", str(repo), "prepare-extract", "--frame", str(base / "f_pii.csv"),
                     "--captures", str(captures), "--provider", "gemini", "--model", "gemini-2.5-flash-lite", "--out-dir", str(wp_dir)])
            with (wp_dir / "EXTRACT_MANIFEST.csv").open(newline="", encoding="utf-8") as fh:
                cid = list(csv.DictReader(fh))[0]["custom_id"]
            (wp_dir / "EO.jsonl").write_text(json.dumps({
                "key": cid,
                "response": {"candidates": [{"content": {"parts": [{"text": json.dumps({"claims": [
                    {"field": "processes", "value": "blow_molding", "scope": "record",
                     "quote": "Contact john.smith@acmepolymer.com for custom injection molding quotes today.", "reason": "pii"},
                    {"field": "processes", "value": "injection_molding", "scope": "record",
                     "quote": "Call Mob: 330-555-0199 for blow molding engineering support right away.", "reason": "phone"},
                    {"field": "processes", "value": "injection_molding", "quote": "Custom injection molding of parts", "reason": "no scope"},
                    # A number that crosses the 160-character cut, and one in a value that is not in the vocabulary
                    {"field": "processes", "value": "call +44 7700 900142", "scope": "record",
                     "quote": "x" * 146 + " Call 330-555-0142 now", "reason": "cut"},
                ]})}]}}]},
            }) + "\n", encoding="utf-8")
            be.main(["--repo-root", str(repo), "ingest-extract", "--manifest", str(wp_dir / "EXTRACT_MANIFEST.csv"),
                     "--batch-output", str(wp_dir / "EO.jsonl"), "--captures", str(captures),
                     "--builder-family", "google", "--builder-model", "gemini-2.5-flash-lite", "--out-dir", str(wp_dir)])
            dropped_raw = (wp_dir / "DROPPED_EXTRACT.csv").read_text(encoding="utf-8")
            self.assertNotIn("john.smith@acmepolymer.com", dropped_raw)
            self.assertNotIn("330-555-0199", dropped_raw)
            self.assertNotIn("330-555", dropped_raw)
            self.assertNotIn("7700", dropped_raw)
            self.assertIn("scope_not_in_vocab", dropped_raw)
            self.assertIn("[redacted-email]", dropped_raw)
            self.assertIn("[redacted-phone]", dropped_raw)

            # FU2: Truncation metadata recorded when text > max_chars
            long_html = b"<!doctype html><html><body><main><p>" + (b"polymer molding " * 1200) + b"</p></main></body></html>"
            sha_long = write_capture(captures, long_html)
            pi.write_csv_atomic(base / "f_long.csv", [{
                "record_table": "organizations", "record_id": "ORG-000001",
                "url": "https://acmepolymer.com/long/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/long/",
                "capture_date": "2026-12-20", "capture_sha256": sha_long,
            }], ["record_table", "record_id", "url", "capture", "capture_date", "capture_sha256"])
            wl = base / "long"
            wl.mkdir()
            be.main(["--repo-root", str(repo), "prepare-extract", "--frame", str(base / "f_long.csv"),
                     "--captures", str(captures), "--provider", "gemini", "--model", "gemini-2.5-flash-lite", "--out-dir", str(wl)])
            with (wl / "EXTRACT_MANIFEST.csv").open(newline="", encoding="utf-8") as fh:
                mrow = list(csv.DictReader(fh))[0]
            self.assertEqual(mrow["truncated"], "true")
            self.assertGreater(int(mrow["original_chars"]), 16000)
            self.assertEqual(int(mrow["sent_chars"]), 16000)

            # FU3: plan and apply refuse a populated task directory and an earlier batch's facts
            html_a = b"<!doctype html><html><body><main><p>Our Akron plant specializes in custom injection molding of polypropylene parts.</p></main></body></html>"
            sha_a = write_capture(captures, html_a)
            qa = "Our Akron plant specializes in custom injection molding of polypropylene parts."
            off_a = str(ceb.capture_text(html_a).index(qa))
            pk = base / "pkt"
            pk.mkdir()
            c1 = {
                "candidate_id": "CND-000001", "record_table": "organizations", "record_id": "ORG-000001",
                "org_id": "ORG-000001", "field": "processes", "value": "injection_molding", "scope": "record",
                "url": "https://acmepolymer.com/a/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/a/",
                "capture_date": "2026-12-20", "capture_sha256": sha_a, "quote_offset": off_a, "quote": qa,
                "builder_family": "google", "builder_model": "g", "extract_reason": "ok",
            }
            r1 = {
                "candidate_id": "CND-000001", "batch_id": be.batch_digest([c1]),
                "claim_digest": be.claim_digest("organizations", "ORG-000001", "processes", "injection_molding", sha_a, qa),
                "record_table": "organizations", "record_id": "ORG-000001",
                "field": "processes", "value": "injection_molding", "url": "https://acmepolymer.com/a/",
                "capture": "https://web.archive.org/web/20261220120000id_/https://acmepolymer.com/a/",
                "capture_date": "2026-12-20", "capture_sha256": sha_a, "quote_offset": off_a, "quote": qa,
                "verdict": "VERIFIED", "raw_verdict": "STATED",
                "reader_family": "openai", "reader_model": "o", "reader_date": "2026-12-25", "reader_reason": "ok",
            }
            pi.write_csv_atomic(pk / "ADMITTED.csv", [c1], be.CANDIDATE_COLS)
            pi.write_csv_atomic(pk / "READS.csv", [r1], be.READ_COLS)
            plan1 = pi.build_plan(pk, captures, "chunk-0", "antigravity chunk-0", "2026-12-25", "google", repo_root=repo)
            c2 = dict(c1, candidate_id="CND-000002", field="materials", value="polypropylene_pp")
            r2 = dict(r1, candidate_id="CND-000002", batch_id=be.batch_digest([c2]),
                      claim_digest=be.claim_digest("organizations", "ORG-000001", "materials", "polypropylene_pp", sha_a, qa),
                      field="materials", value="polypropylene_pp")
            pk2 = base / "pkt2"
            pk2.mkdir()
            pi.write_csv_atomic(pk2 / "ADMITTED.csv", [c2], be.CANDIDATE_COLS)
            pi.write_csv_atomic(pk2 / "READS.csv", [r2], be.READ_COLS)
            plan2 = pi.build_plan(pk2, captures, "chunk-0", "antigravity chunk-0", "2026-12-25", "google", repo_root=repo)
            pi.apply_plan(plan1, pk, repo_root=repo)
            task_dir, held = repo / "tasks" / "chunk-0", repo / "data" / "facts" / "chunk-0.csv"
            orig_proof, orig_facts = (task_dir / "BINDING_PROOF.csv").read_bytes(), held.read_bytes()
            with self.assertRaisesRegex(FileExistsError, "non-empty task directory"):
                pi.apply_plan(plan2, pk2, repo_root=repo)
            self.assertEqual((task_dir / "BINDING_PROOF.csv").read_bytes(), orig_proof)
            task_dir.rename(base / "elsewhere")  # only the facts file is left to stop the batch
            with self.assertRaisesRegex(FileExistsError, "chunk-0.csv"):
                pi.apply_plan(plan2, pk2, repo_root=repo)
            with self.assertRaisesRegex(FileExistsError, "facts of an earlier batch"):
                pi.build_plan(pk2, captures, "chunk-0", "antigravity chunk-0", "2026-12-25", "google", repo_root=repo)
            self.assertEqual(held.read_bytes(), orig_facts)


if __name__ == "__main__":
    unittest.main()
