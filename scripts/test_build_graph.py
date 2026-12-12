#!/usr/bin/env python3
"""Tests for scripts/build_graph.py: privacy whitelist, tag vocabulary, edge integrity.

Run from the repo root:  python3 -m unittest scripts/test_build_graph.py
"""
import importlib.util
import json
import unittest
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
SPEC = importlib.util.spec_from_file_location("build_graph", HERE / "build_graph.py")
bg = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(bg)

# AGENTS.md section 6: only these public fields may reach the page
ALLOWED = {"id", "k", "g", "l", "r", "c", "s", "n", "oh", "p", "m", "w", "d", "x"}


class BuildGraphTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.nodes, cls.edges = bg.build_graph()

    def test_only_whitelisted_fields(self):
        extra = {k for n in self.nodes for k in n} - ALLOWED
        self.assertEqual(extra, set(), f"non-whitelisted fields written to the page: {extra}")

    def test_no_people_or_notes(self):
        blob = json.dumps(self.nodes)
        self.assertNotIn("PERSON-", blob)
        self.assertNotRegex(blob, r"\bCRM\b")
        self.assertNotRegex(blob, r"(?<![A-Za-z])working/")  # workshop paths live only in notes/sources

    def test_vocabulary_tags_are_in_vocabulary(self):
        voc = bg.vocab()
        for n in self.nodes:
            if n["k"] in voc and not n.get("x"):
                self.assertIn(n["id"].split(":", 1)[1], voc[n["k"]], n["id"])

    def test_edges_reference_nodes_and_are_unique(self):
        self.assertEqual(len(self.edges), len(set(self.edges)))
        for i, j, t, _ in self.edges:
            self.assertTrue(0 <= i < j < len(self.nodes), (i, j, t))

    def test_withheld_value_is_not_a_graph_tag(self):  # SCHEMA 4.24 plant: every holder of one token is withheld
        token = next(n["id"].split(":", 1)[1] for n in self.nodes if n["k"] == "proc")
        self.assertIn(f"proc:{token}", {n["id"] for n in self.nodes})
        rows = [dict(record_table=t, record_id=r[idc], field="processes", value=token, basis="not_found_pending_refetch", evidence_id="", basis_date="")
                for t, idc in (("organizations", "org_id"), ("sites", "site_id")) for r in bg.shards(t)
                if token in bg.vals(r["processes"])]
        real_read = bg.read
        with patch.object(bg, "read", lambda path: rows if Path(path).name == "value_basis.csv" else real_read(path)):
            nodes, edges = bg.build_graph()
        def holders(ns, es):   # organizations linked to the tag (an institution's program specialties can still carry it)
            idx = {n["id"]: i for i, n in enumerate(ns)}
            tag = idx.get(f"proc:{token}")
            return {ns[i if j == tag else j]["id"] for i, j, *_ in es if tag in (i, j) and ns[i if j == tag else j]["k"] == "org"}
        self.assertTrue(holders(self.nodes, self.edges))
        self.assertEqual(holders(nodes, edges), set())

    def test_record_to_value_edge_carries_its_basis_label(self):  # review 2026-11-24: the label belongs to the link
        token = next(n["id"].split(":", 1)[1] for n in self.nodes if n["k"] == "proc" and not n.get("x"))
        rows = [dict(record_table=t, record_id=r[idc], field="processes", value=token, basis="filing", evidence_id="EVD-1", basis_date="")
                for t, idc in (("organizations", "org_id"), ("sites", "site_id")) for r in bg.shards(t) if token in bg.vals(r["processes"])]
        real_read = bg.read
        with patch.object(bg, "read", lambda path: rows if Path(path).name == "value_basis.csv" else real_read(path)):
            nodes, edges = bg.build_graph()
        tag = next(i for i, n in enumerate(nodes) if n["id"] == f"proc:{token}")
        org_edges = [e for e in edges if tag in e[:2] and nodes[e[0] if e[1] == tag else e[1]]["k"] == "org"]
        self.assertTrue(org_edges)
        self.assertEqual({e[3] for e in org_edges}, {"from a filing"})
        self.assertIn("from a filing", json.dumps(json.loads(bg.data_text(nodes, edges))["edges"]))

    def test_links_with_an_email_are_not_exported_by_any_graph_builder(self):
        for u in ("https://x.example/?m=a%40b.example", "x.example/?m=a@b.example", "https://x.example/%2540"):
            self.assertEqual(bg.https(u), "", u)
        self.assertEqual(bg.https("x.example/about"), "https://x.example/about")
        self.assertEqual(bg.public_description("exists only in the crm record"), "")      # lowercase too

    def test_description_that_refers_to_the_crm_is_not_copied_to_the_graph(self):
        self.assertEqual(bg.public_description("Exists only in the PIC CRM record."), "")
        self.assertEqual(bg.public_description("Molds things."), "Molds things.")
        self.assertEqual(bg.public_description(""), "")

    def test_page_renders(self):
        html = bg.page(self.nodes[:5], [])
        self.assertIn("<title>Industry graph | Polymer Industry Atlas</title>", html)
        self.assertNotIn("__DATA__", bg.data_text(self.nodes[:5], []))
        self.assertNotIn("__DATA__", html)


class GeoAndEventsTests(unittest.TestCase):
    """The map hybrid and the 3D events page reuse build_graph(); check their own outputs."""

    @classmethod
    def setUpClass(cls):
        def load(name):
            spec = importlib.util.spec_from_file_location(name, HERE / f"{name}.py")
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            return m
        cls.geo = load("build_geo_graph").build_data()
        cls.events = load("build_events_3d")
        cls.ev = cls.events.build_data()

    def test_geo_fields_whitelisted(self):
        self.assertEqual({k for s in self.geo["sites"] for k in s} - {"n", "o", "c", "s", "y", "p", "la", "lo"}, set())
        self.assertEqual({k for o in self.geo["orgs"] for k in o} - {"id", "l", "r", "c", "s", "w", "d", "m", "t", "tl"}, set())   # tl: SCHEMA 4.24 basis labels aligned with t
        self.assertNotRegex(json.dumps(self.geo), r"\bCRM\b")

    def test_geo_tag_labels_align_with_tags(self):
        labelled = [o for o in self.geo["orgs"] if "tl" in o]
        self.assertTrue(labelled)
        for o in labelled:
            self.assertEqual(len(o["tl"]), len(o["t"]))
            self.assertTrue(set(o["tl"]) <= {"", "stated", "from a filing", "implied", "not yet checked"})

    def test_geo_refs_valid(self):
        n_o, n_t = len(self.geo["orgs"]), len(self.geo["tags"])
        for s in self.geo["sites"]:
            self.assertTrue(0 <= s["o"] < n_o)
            self.assertTrue(-90 <= s["la"] <= 90 and -180 <= s["lo"] <= 180)
        for o in self.geo["orgs"]:
            self.assertTrue(all(0 <= t < n_t for t in o["t"]))

    def test_events_links_and_fields(self):
        ids = {n["id"] for n in self.ev["nodes"]}
        self.assertEqual(len(ids), len(self.ev["nodes"]))
        for l in self.ev["links"]:
            self.assertIn(l["source"], ids)
            self.assertIn(l["target"], ids)
            self.assertIn(l["role"], {"exhibitor", "sponsor", "speaker", "organizer", "host", "attendee"})  # SCHEMA 4.12.2 role enum (v1.12)
        self.assertNotIn("PERSON-", json.dumps(self.ev))

    def test_event_roster_keeps_every_pic18_org(self):
        event = {"event_id": "EVT-000001", "name": "Fixture Show", "organizer_name": "Fixture Organizer"}
        orgs = [{"id": f"ORG-{i:06d}", "k": "org", "l": f"Company {i}", "p": 1}
                for i in range(1, 11)]
        participation = [
            {"participation_id": f"EVP-{i:06d}", "event_id": event["event_id"], "org_id": org["id"],
             "edition_year": "2026", "evidence_date": "2026-11-01",
             "role": "attendee" if i < 9 else "host"}
            for i, org in enumerate(orgs)
        ]
        participation.append({**participation[0], "participation_id": "EVP-000011", "role": "exhibitor", "edition_year": "2025"})
        with (patch.object(self.events.bg, "build_graph", return_value=(orgs, [])),
              patch.object(self.events.bg, "read", side_effect=[[event], participation])):
            data = self.events.build_data()
        self.assertEqual([link["target"] for link in data["links"]], [org["id"] for org in orgs])
        self.assertEqual([link["role"] for link in data["links"]], ["exhibitor"] + ["attendee"] * 8 + ["host"])
        script = self.events.script_text()                     # the roster code lives in trade-shows.js, not in the page
        self.assertIn('p12.map((p) => `<span class="chip" data-org-id="${esc(p.id)}">${esc(p.l)}</span>`)', script)
        self.assertNotIn("p12.slice", script)
        self.assertIn("10 organization rows", self.events.page(data))  # the phone summary names its unit


    def test_listings_are_not_the_one_role_graph_projection(self):
        ids = {n["id"] for n in self.ev["nodes"]}
        expected = {p["participation_id"]: (p["event_id"], p["org_id"], p["edition_year"], p["role"], p["evidence_date"])
                    for p in bg.read(bg.DATA / "event_participation.csv") if p["org_id"] in ids}
        items = self.ev["listings"]
        self.assertEqual(len(items), len(expected))
        self.assertEqual({p["id"]: (p["event"], p["org"], p["year"], p["role"], p["date"]) for p in items}, expected)
        self.assertEqual(len(self.ev["links"]), len({v[:2] for v in expected.values()}))
        def roles(event, org):
            return sorted((p["year"], p["role"]) for p in items if p["event"] == event and p["org"] == org)
        self.assertEqual(roles("EVT-000072", "ORG-000132"),
                         [("2025", "exhibitor"), ("2025", "sponsor"), ("2026", "exhibitor"), ("2027", "exhibitor")])
        self.assertEqual(roles("EVT-000021", "ORG-000238"),
                         [("2025", "exhibitor"), ("2026", "sponsor"), ("2027", "exhibitor")])

    def test_event_citation_boundary(self):
        for url in ("javascript:alert(1)", "mailto:a@b.test", "https:///missing", "https://example.org:bad",
                    "https://user:pass@host.test/", "https://x.test/%2540", "https://x.test/ a", "app listing",
                    "https://localhost/", "https://example.org/?token=secret", "https://example.org/%0Acontact", ""):
            self.assertEqual(self.events.public_url(url), "", url)
        self.assertEqual(self.events.public_url("https://example.org/report?year=2025"),
                         "https://example.org/report?year=2025")
        row = dict(participation_id="EVP-000123", role="speaker", edition_year="2026", evidence_date="2026-02-11",
                   org_id="ORG-000001", event_id="EVT-000001", role_detail="Private name", notes="Private notes",
                   evidence_source_url="app listing", evidence_source_name="Contact person@example.com")
        obj = self.events.listing(row)
        self.assertEqual(obj["url"], "")
        self.assertNotRegex(json.dumps(obj), "Private|example.com|app listing")
        for key in ("participation_id", "role", "edition_year", "event_id", "org_id"):
            with self.assertRaises(ValueError, msg=key):
                self.events.listing(dict(row, **{key: "broken"}))

    def test_full_roster_has_a_static_route(self):
        page = self.events.page(self.ev)
        self.assertIn("events-list.html", page)
        self.assertNotIn('<script src="../vendor/', page)
        static = self.events.roster_page(self.ev)
        self.assertEqual(static.count('id="EVP-'), len(self.ev["listings"]))
        self.assertIn('id="EVP-001589"', static)
        self.assertIn('href="../orgs/ORG-000132.html"', static)
        self.assertIn("No public link", static)
        self.assertNotIn("role_detail", static)


class NetworkReaderTests(unittest.TestCase):
    """Reconcile published network identities and scopes with the shards independently."""

    @classmethod
    def setUpClass(cls):
        spec = importlib.util.spec_from_file_location("geo", HERE / "build_geo_graph.py")
        cls.geo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.geo)
        cls.nodes, cls.edges = bg.build_graph()
        cls.owners = {r["org_id"]: r for table in (bg.shards("organizations"), bg.read(bg.DATA / "ecosystem.csv"))
                      for r in table if r["status"] not in {"closed", "acquired", "merged"}}
        cls.sites = [s for s in bg.shards("sites") if s["operating_status"] != "closed"]

    def test_graph_owners_footprints_and_status(self):
        owners = [n for n in self.nodes if n["k"] in {"org", "eco"}]
        self.assertCountEqual((n["id"] for n in owners), self.owners.keys())
        pic = {s["org_id"] for s in self.sites if s["state"] == "OH" and s["county"] in bg.PIC18}
        status = bg.other_status()
        for n in owners:
            oid = n["id"]
            row = self.owners[oid]
            expected = (row["state"] == "OH" and row["county"] in bg.PIC18 if n["k"] == "eco" else
                        oid in pic or (row["hq_state"] == "OH" and row["hq_county"] in bg.PIC18))
            self.assertEqual(bool(n["p"]), expected, oid)
            self.assertEqual(status.get(oid, "active"), row["status"], oid)
            self.assertEqual(bool(n["m"]), row["pic_member"] == "true", oid)

    def test_mapped_site_identity_and_tag_basis(self):
        data = self.geo.build_data()
        sites = {s["site_id"]: s for s in self.sites if s["org_id"] in self.owners and s["latitude"] and s["longitude"]}
        self.assertCountEqual((d[0] for d in data["details"]), sites.keys())
        for s, (sid, status, precision) in zip(data["sites"], data["details"], strict=True):
            row = sites[sid]
            self.assertEqual((data["orgs"][s["o"]]["id"], status, precision, s["n"]),
                             (row["org_id"], row["operating_status"], row["geocode_precision"], row["site_name"]))
            self.assertEqual(bool(s["p"]), row["state"] == "OH" and row["county"] in bg.PIC18)
        mapped = {o["id"] for o in data["orgs"]}
        self.assertEqual(mapped, {s["org_id"] for s in sites.values()})
        expected = {(self.nodes[i]["id"], self.nodes[j]["id"], b) for i,j,_,b in self.edges
                    if self.nodes[i]["id"] in mapped and self.nodes[j]["k"] in {"proc","mat","mkt"}}
        self.assertCountEqual(((o["id"], data["tags"][t]["id"], b) for o in data["orgs"]
                               for t,b in zip(o["t"], o.get("tl", [""] * len(o["t"])), strict=True)), expected)


if __name__ == "__main__":
    unittest.main()
