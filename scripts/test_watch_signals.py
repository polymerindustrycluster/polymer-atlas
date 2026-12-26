#!/usr/bin/env python3
"""
Unit, integration, and planted-defect tests for scripts/watch_signals.py (IDEA C-06).
All tests run offline and never touch the network or modify data/.
"""

from __future__ import annotations

import csv
import json
import os
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET

SCRIPTS_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.dirname(SCRIPTS_DIR)
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

import watch_signals as ws


class TestWatchSignals(unittest.TestCase):
    def setUp(self) -> None:
        self.rules = ws.load_rules(ws.DEFAULT_RULES_PATH)
        self.compiled = ws.compile_rules(self.rules)
        self.assertEqual(self.compiled["errors"], [])

    def test_01_planted_rules_defects_rejected(self) -> None:
        # Planted defect A: removing mandatory licensed/LinkedIn blocked host must fail
        bad1 = json.loads(json.dumps(self.rules))
        bad1["blocked_hosts"] = [h for h in bad1["blocked_hosts"] if h != "linkedin.com"]
        c1 = ws.compile_rules(bad1)
        self.assertTrue(any("linkedin.com" in e for e in c1["errors"]))

        # Planted defect B: invalid regex in marcom_categories must fail
        bad2 = json.loads(json.dumps(self.rules))
        bad2["marcom_categories"][0]["keywords"].append("[unclosed_regex")
        c2 = ws.compile_rules(bad2)
        self.assertTrue(any("Invalid regex" in e for e in c2["errors"]))

    def test_02_blocked_hosts_refused_before_network(self) -> None:
        fetcher = ws.PoliteFetcher(self.compiled["blocked_hosts"], timeout=1.0)
        for url in (
            "https://www.linkedin.com/company/goodyear",
            "https://www.plasticsnews.com/rss.xml",
            "https://sub.rubbernews.com/feed",
            "https://zoominfo.com/c/foo",
        ):
            res = fetcher.fetch(url)
            self.assertFalse(res["ok"])
            self.assertEqual(res["error"], "blocked_host_policy")

    def test_03_parse_rss2_atom_and_html_rejection(self) -> None:
        rss_xml = b"""<?xml version="1.0" encoding="UTF-8"?>
        <rss version="2.0"><channel>
          <title>Acme Polymers News</title>
          <item>
            <title>Acme Launches Bio-Based Compound & Recyclable Resin</title>
            <link>https://acmepolymers.com/news/bio-compound</link>
            <pubDate>Tue, 22 Dec 2026 14:00:00 GMT</pubDate>
            <description><![CDATA[<p>New <b>ISCC PLUS</b> circular polymer grade.</p>]]></description>
          </item>
        </channel></rss>"""
        ftype, items, err = ws.parse_feed_xml(rss_xml, "https://acmepolymers.com/feed/")
        self.assertEqual(ftype, "rss2")
        self.assertEqual(err, "")
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0]["published_date"], "2026-12-22")
        self.assertIn("ISCC PLUS", items[0]["excerpt"])

        atom_xml = b"""<?xml version="1.0" encoding="utf-8"?>
        <feed xmlns="http://www.w3.org/2005/Atom">
          <title>Beta Rubber</title>
          <entry>
            <title>Beta Rubber Acquires Akron Molding Co.</title>
            <link rel="alternate" href="/press/akron-molding"/>
            <updated>2026-12-18T09:30:00Z</updated>
            <summary>Strategic acquisition expands Summit County footprint.</summary>
          </entry>
        </feed>"""
        ftype2, items2, err2 = ws.parse_feed_xml(atom_xml, "https://betarubber.com/atom.xml")
        self.assertEqual(ftype2, "atom")
        self.assertEqual(err2, "")
        self.assertEqual(items2[0]["url"], "https://betarubber.com/press/akron-molding")
        self.assertEqual(items2[0]["published_date"], "2026-12-18")

        html_payload = b"<!DOCTYPE html><html><head><title>News</title></head><body>Not RSS</body></html>"
        ftype3, items3, err3 = ws.parse_feed_xml(html_payload, "https://example.com/feed")
        self.assertEqual(ftype3, "html_not_feed")
        self.assertEqual(items3, [])
        self.assertEqual(err3, "html_returned_for_feed")

    def test_04_a11_047_feed_domain_mismatch_detector(self) -> None:
        good_items = [
            {"url": "https://www.acmepolymers.com/news/post-1"},
            {"url": "https://acmepolymers.com/blog/post-2"},
        ]
        self.assertEqual(
            ws.check_a11_047_domain_overlap(good_items, "https://acmepolymers.com", ""),
            "ok (2/2)",
        )
        # Planted defect: feed serving 100% off-domain spam/wire links
        bad_items = [
            {"url": "https://spam-aggregator.example.org/p/1"},
            {"url": "https://unrelated-host.net/p/2"},
        ]
        chk = ws.check_a11_047_domain_overlap(bad_items, "https://acmepolymers.com", "")
        self.assertTrue(chk.startswith("domain_mismatch"))

    def test_05_parse_html_newsroom_and_autodiscovery(self) -> None:
        sample_html = b"""<!DOCTYPE html><html><head>
          <title>Acme Polymers Newsroom</title>
          <link rel="alternate" type="application/rss+xml" title="Acme RSS" href="/news/feed/" />
          <script type="application/ld+json">
          {"@context":"https://schema.org","@type":"NewsArticle",
           "headline":"Acme Breaks Ground on $25 Million Akron Expansion",
           "url":"/news/akron-expansion",
           "datePublished":"2026-12-15",
           "description":"Adds 60 new jobs in Summit County with JobsOhio support."}
          </script>
        </head><body>
          <nav><a href="/newsroom">Newsroom</a><a href="https://otherdomain.com/news">Offsite</a></nav>
          <article>
            <span>December 10, 2026</span>
            <a href="/news/iso-17025-testing-lab">Acme Testing Lab Earns ISO/IEC 17025 Accreditation</a>
          </article>
        </body></html>"""
        parsed = ws.parse_html_newsroom(sample_html, "https://www.acmepolymers.com/newsroom")
        self.assertEqual(len(parsed["alternate_feeds"]), 1)
        self.assertEqual(parsed["alternate_feeds"][0]["url"], "https://www.acmepolymers.com/news/feed/")
        self.assertEqual(len(parsed["items"]), 2)
        self.assertEqual(parsed["items"][0]["published_date"], "2026-12-15")
        self.assertEqual(parsed["items"][1]["published_date"], "2026-12-10")
        # Off-domain links must never enter nav candidates
        self.assertTrue(all("otherdomain.com" not in u for u in parsed["newsroom_nav_candidates"]))

    def test_06_parse_sec_submissions_json(self) -> None:
        sec_payload = json.dumps({
            "cik": "0000042582",
            "filings": {
                "recent": {
                    "form": ["8-K", "10-Q", "8-K"],
                    "filingDate": ["2026-12-20", "2026-11-05", "2025-01-10"],
                    "accessionNumber": ["0000042582-26-000101", "0000042582-26-000088", "0000042582-25-000002"],
                    "primaryDocument": ["gt-20261220.htm", "gt-q3.htm", "old.htm"],
                    "primaryDocDescription": ["8-K", "10-Q", "8-K"],
                    "items": [["2.05", "8.01"], [], ["2.01"]],
                }
            },
        }).encode("utf-8")
        filings = ws.parse_sec_submissions_json(
            sec_payload,
            "0000042582",
            self.compiled["sec_form_types"],
            "2026-12-01",
            self.compiled["sec_8k_item_map"],
        )
        self.assertEqual(len(filings), 1)
        self.assertEqual(filings[0]["sec_form"], "8-K")
        self.assertEqual(filings[0]["sec_items"], ["2.05", "8.01"])
        self.assertIn("https://www.sec.gov/Archives/edgar/data/42582/000004258226000101/gt-20261220.htm", filings[0]["url"])

    def test_07_two_lane_classification_and_noise_filter(self) -> None:
        org = {
            "org_id": "ORG-000003",
            "display_name": "Goodyear",
            "legal_name": "The Goodyear Tire & Rubber Company",
            "hq_state": "OH",
            "priority_tier": "PIC_MEMBER",
            "priority_rank": 1,
            "member_tier": "Investing Partners",
            "monitor_watch": True,
            "status": "active",
        }
        # Noise must be dropped
        self.assertIsNone(ws.classify_item({"title": "Privacy Policy", "url": "https://x.com/p", "excerpt": ""}, self.compiled, org))

        # Expansion + M&A triggers BOTH Marcom Digest AND Atlas Maintenance Lead
        c = ws.classify_item(
            {
                "source_type": "rss_feed",
                "title": "Goodyear Acquires Sustainable Tire Recycling Startup in Akron Expansion",
                "url": "https://www.goodyear.com/news/akron-recycling",
                "published_date": "2026-12-20",
                "excerpt": "New plant expansion backed by JobsOhio.",
            },
            self.compiled,
            org,
        )
        self.assertIsNotNone(c)
        self.assertTrue(c["include_marcom"])
        self.assertEqual(c["marcom_category"], "expansion_investment")
        sig_ids = {s["id"] for s in c["atlas_signals"]}
        self.assertIn("ma_acquisition", sig_ids)
        self.assertIn("relocation_new_site", sig_ids)

        # Watch-flagged org ordinary post still emits liveness_activity lead
        c2 = ws.classify_item(
            {
                "source_type": "rss_feed",
                "title": "Goodyear Hosts Quarterly Community Day",
                "url": "https://www.goodyear.com/news/community",
                "published_date": "2026-12-21",
                "excerpt": "Volunteers gather in Akron.",
            },
            self.compiled,
            org,
        )
        self.assertEqual([s["id"] for s in c2["atlas_signals"]], ["liveness_activity"])

    def test_08_warn_csv_offline_run_and_incremental_state(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            warn_csv = os.path.join(tmp, "ohio_warn.csv")
            with open(warn_csv, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["Company Name", "City", "County", "State", "Notice Date", "Effective Date", "Employees Affected", "Action Type"])
                w.writerow(["Avient Corporation", "Avon Lake", "Lorain", "OH", "2026-12-19", "2027-02-20", "45", "Layoff"])

            out1 = os.path.join(tmp, "run1")
            out2 = os.path.join(tmp, "run2")
            state_file = os.path.join(tmp, "seen_state.json")

            rc1 = ws.main([
                "--repo-root", REPO_ROOT,
                "run",
                "--cohort", "pic-members",
                "--since", "2026-12-01",
                "--offline",
                "--warn-csv", warn_csv,
                "--state-file", state_file,
                "--out-dir", out1,
            ])
            self.assertEqual(rc1, 0)

            # Verify all 6 artifacts exist and XML is well-formed
            for fname in (
                "marcom_digest.md",
                "marcom_digest.html",
                "marcom_feed.xml",
                "atlas_leads.csv",
                "feed_health.csv",
                "run_summary.json",
            ):
                self.assertTrue(os.path.exists(os.path.join(out1, fname)), f"Missing {fname}")

            ET.parse(os.path.join(out1, "marcom_feed.xml"))
            with open(os.path.join(out1, "atlas_leads.csv"), newline="", encoding="utf-8") as f:
                leads = list(csv.DictReader(f))
            self.assertGreaterEqual(len(leads), 1)
            self.assertEqual(leads[0]["org_id"], "ORG-000001")
            self.assertEqual(leads[0]["signal_type"], "closure_layoff_warn")
            self.assertIn("WARN alone settles nothing", leads[0]["recommended_action"])

            # Second run with same --state-file must deduplicate to 0 new items
            rc2 = ws.main([
                "--repo-root", REPO_ROOT,
                "run",
                "--cohort", "pic-members",
                "--since", "2026-12-01",
                "--offline",
                "--warn-csv", warn_csv,
                "--state-file", state_file,
                "--out-dir", out2,
            ])
            self.assertEqual(rc2, 0)
            with open(os.path.join(out2, "run_summary.json"), encoding="utf-8") as f:
                s2 = json.load(f)
            self.assertEqual(s2["total_new_items"], 0)

    def test_09_coverage_subcommand_on_live_repo(self) -> None:
        rc = ws.main(["--repo-root", REPO_ROOT, "coverage", "--json"])
        self.assertEqual(rc, 0)

    def test_10_discover_rejects_homepage_redirect_and_deep_article_slugs(self) -> None:
        html_bytes = b"""<html><body>
          <a href="/news/feb25-ms-tour-announcement/">Tour Post</a>
          <a href="/news/">News</a>
        </body></html>"""
        parsed = ws.parse_html_newsroom(html_bytes, "https://novationsi.com/")
        self.assertEqual(parsed["newsroom_nav_candidates"], ["https://novationsi.com/news"])

        class _RedirectFetcher:
            def fetch(self, url: str, accept: str | None = None) -> dict:
                # Simulates a site whose /news redirects back to /
                return {
                    "ok": True,
                    "status": 200,
                    "final_url": "https://additiveeng.com/",
                    "content_type": "text/html",
                    "body": b"<html><head><title>Home</title></head><body>Welcome</body></html>",
                    "error": "",
                }

        org = {
            "org_id": "ORG-000211",
            "display_name": "AES",
            "priority_tier": "PIC_MEMBER",
            "website": "https://additiveeng.com/",
            "newsroom_url": "",
            "newsroom_feed_url": "",
        }
        res = ws.discover_for_org(org, _RedirectFetcher(), max_fetches=4)
        self.assertEqual(res["proposed_newsroom_url"], "")
        self.assertEqual(res["verdict"], "NO_NEWSROOM_FOUND")

    def test_11_oembed_filtered_and_standalone_merger_detected(self) -> None:
        html_bytes = b"""<html><head>
          <link rel="alternate" type="text/xml+oembed" href="https://example.com/wp-json/oembed/1.0/embed?format=xml" />
          <link rel="alternate" type="application/rss+xml" href="https://example.com/comments/feed/" />
          <link rel="alternate" type="application/rss+xml" href="https://example.com/feed/" />
        </head><body></body></html>"""
        parsed = ws.parse_html_newsroom(html_bytes, "https://example.com/news/")
        self.assertEqual([f["url"] for f in parsed["alternate_feeds"]], ["https://example.com/feed/"])

        org = {
            "org_id": "ORG-000372",
            "display_name": "Huntsman Corporation",
            "legal_name": "Huntsman Corporation",
            "hq_state": "TX",
            "priority_tier": "PIC_MEMBER",
            "priority_rank": 1,
            "member_tier": "Investing Partners",
            "monitor_watch": False,
            "status": "active",
        }
        c = ws.classify_item(
            {
                "source_type": "rss_feed",
                "title": "Olin and Huntsman Announce Expected January 4 Closing Date for Merger",
                "url": "https://www.huntsman.com/news/merger",
                "published_date": "2026-12-18",
                "excerpt": "",
            },
            self.compiled,
            org,
        )
        self.assertIsNotNone(c)
        self.assertIn("ma_acquisition", {s["id"] for s in c["atlas_signals"]})

    def test_12_bare_domain_normalization_and_scheme_guard(self) -> None:
        from unittest import mock

        fetcher = ws.PoliteFetcher(blocked_hosts={"linkedin.com"}, per_host_delay=0.0)

        # Bare blocked host still caught by blocked_host_policy after https:// normalization
        r_blocked = fetcher.fetch("linkedin.com/company/goodyear")
        self.assertFalse(r_blocked["ok"])
        self.assertEqual(r_blocked["error"], "blocked_host_policy")
        self.assertEqual(r_blocked["final_url"], "https://linkedin.com/company/goodyear")

        # Empty and non-http(s) schemes return clean errors instead of ValueError
        r_empty = fetcher.fetch("   ")
        self.assertEqual(r_empty["error"], "empty_url")
        r_mailto = fetcher.fetch("mailto:info@example.com")
        self.assertEqual(r_mailto["error"], "unsupported_scheme:mailto")
        r_ftp = fetcher.fetch("ftp://example.com/feed.xml")
        self.assertEqual(r_ftp["error"], "unsupported_scheme:ftp")

        # Bare domain normalizes to https:// and passes cleanly to urllib.request.urlopen
        seen_urls: list[str] = []

        class _FakeResp:
            status = 200
            headers = {"Content-Type": "text/html"}

            def geturl(self) -> str:
                return "https://aerocaseinc.com/"

            def read(self, _n: int = -1) -> bytes:
                return b"<html><title>Aero Case</title></html>"

            def __enter__(self):
                return self

            def __exit__(self, *args):
                return False

        def _fake_urlopen(req, timeout=None):
            seen_urls.append(req.full_url)
            return _FakeResp()

        with mock.patch("urllib.request.urlopen", side_effect=_fake_urlopen):
            r_ok = fetcher.fetch("aerocaseinc.com")
        self.assertTrue(r_ok["ok"])
        self.assertEqual(seen_urls, ["https://aerocaseinc.com"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
