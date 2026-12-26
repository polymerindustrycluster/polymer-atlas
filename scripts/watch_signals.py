#!/usr/bin/env python3
"""
Polymer Industry Atlas — Two-Lane Company News & Signals Monitor + Marcom Digest
=================================================================================
IDEA C-06 / C-03 runner (owner battery 2026-11-04 B-NEWS dry-run-to-PR ruling).

Strictly READ-ONLY against canonical data/ tables (AGENTS.md §2–§3).
Never auto-edits data/ CSVs and never bypasses CAPTCHAs or bot walls.

Reads canonical Atlas tables:
  - data/organizations_*.csv  (newsroom_url, newsroom_feed_url, monitor_watch)
  - data/sites_*.csv          (PIC-18 & Ohio active A–C site membership)
  - data/members.csv          (PIC member priority tier)
  - data/registry_links.csv   (SEC_CIK direct public filers)
  - optional --extra-sources  (staged review-packet newsrooms/feeds)
  - optional --warn-csv       (state WARN notice CSV export)

Produces TWO distinct outputs from a single zero-LLM-cost polling pass:
  Lane A — PIC Marcom Digest:
    - marcom_digest.md        (Markdown weekly brief, grouped by priority & category)
    - marcom_digest.html      (Self-contained browser/email-ready HTML newsletter)
    - marcom_feed.xml         (Valid RSS 2.0 feed for Slack / Teams / RSS readers)
  Lane B — Polymer Atlas Maintenance Queue (read-only leads for human/verifier PRs):
    - atlas_leads.csv         (M&A, closures/WARN, new facilities, SEC 8-K, liveness)
    - feed_health.csv         (HTTP health, A11-047 domain overlap, autodiscovered feeds)
    - run_summary.json        (Machine-readable run telemetry)

Subcommands:
  coverage        Instant zero-network audit of newsroom/feed/SEC readiness
  validate-rules  Validate scripts/signal_rules.json regexes and guardrails
  run             Poll feeds / SEC EDGAR / WARN CSV / HTML newsrooms and emit outputs
  discover        Politely probe missing newsroom_url / newsroom_feed_url (<=6 fetches/org)
"""

from __future__ import annotations

import argparse
import concurrent.futures
import csv
import datetime as dt
import email.utils
import glob
import hashlib
import html
from html.parser import HTMLParser
import json
import os
import re
import sys
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape as xml_escape

REPO_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DEFAULT_RULES_PATH = os.path.join(REPO_ROOT, "scripts", "signal_rules.json")

USER_AGENT = (
    "PolymerIndustryAtlas-SignalMonitor/1.0 "
    "(+https://github.com/polymerindustrycluster/polymer-atlas; "
    "contact: polymerindustrycluster@users.noreply.github.com)"
)
SEC_USER_AGENT = os.environ.get(
    "ATLAS_SEC_USER_AGENT",
    "PolymerIndustryCluster info@polymerindustrycluster.org",
)

PIC18_COUNTIES = {
    "Ashland", "Ashtabula", "Columbiana", "Cuyahoga", "Erie", "Geauga",
    "Huron", "Lake", "Lorain", "Mahoning", "Medina", "Portage",
    "Richland", "Stark", "Summit", "Trumbull", "Tuscarawas", "Wayne",
}

PRIORITY_ORDER = {
    "PIC_MEMBER": 1,
    "WATCH_FLAGGED": 2,
    "PIC_18": 3,
    "OHIO": 4,
    "NATIONAL": 5,
}
PRIORITY_LABELS = {
    "PIC_MEMBER": "PIC Members",
    "WATCH_FLAGGED": "Watch-Flagged (monitor_watch)",
    "PIC_18": "PIC-18 Northeast Ohio",
    "OHIO": "Rest of Ohio",
    "NATIONAL": "National Cluster",
}

# Exact V-58 domain helper mirrored from scripts/validate.py
_SLD2 = {
    "co", "com", "org", "net", "ac", "gov", "edu", "ne", "or", "go", "gob",
    "nic", "ltd", "plc", "sch", "mil",
}

MAX_BODY_BYTES = 2 * 1024 * 1024  # 2 MB cap per HTTP response

NEWSROOM_PATH_PROBES = [
    "/news",
    "/newsroom",
    "/news-events",
    "/news-and-events",
    "/press-releases",
    "/media",
    "/blog",
    "/en/news-events",
]
FEED_PATH_PROBES = [
    "/feed/",
    "/news/feed/",
    "/rss.xml",
    "/blog/rss.xml",
]
NEWSROOM_LINK_RE = re.compile(
    r"(^|/)(news|newsroom|news-events|news-and-events|press|press-releases?|press-room|media|media-center|announcements|blog|insights|stories|updates)(/|$)",
    re.I,
)
BOT_WALL_RE = re.compile(
    r"(cf-browser-verification|just a moment\.\.\.|attention required! \| cloudflare|"
    r"g-recaptcha|hcaptcha|px-captcha|access denied|enable javascript and cookies|"
    r"verify you are human)",
    re.I,
)
LEGAL_SUFFIX_RE = re.compile(
    r"\b(incorporated|inc\.?|llc|l\.l\.c\.?|ltd\.?|limited|corp\.?|corporation|"
    r"co\.?|company|lp|l\.p\.?|llp|plc|gmbh|ag|s\.a\.?|usa|u\.s\.a\.?|holdings?|group|the)\b",
    re.I,
)


# ---------------------------------------------------------------------------
# Domain & normalization helpers (V-58 & AGENTS.md §3 parity)
# ---------------------------------------------------------------------------

def url_host(url: str) -> str | None:
    if not url or any(c.isspace() for c in url):
        return None
    try:
        parsed = urllib.parse.urlparse(url if "://" in url else "https://" + url)
        _ = parsed.port
        host = (parsed.hostname or "").rstrip(".")
        host = host.encode("idna").decode("ascii").lower()
    except (ValueError, UnicodeError):
        return None
    if parsed.scheme.lower() not in ("http", "https") or "." not in host:
        return None
    return host


def reg_domain(url: str) -> str:
    host = url_host(url) or ""
    if not host:
        return ""
    parts = host.split(".")
    if len(parts) >= 3 and parts[-2] in _SLD2 and len(parts[-1]) == 2:
        return ".".join(parts[-3:])
    return ".".join(parts[-2:])


def same_reg_domain(url_a: str, url_b: str) -> bool:
    da, db = reg_domain(url_a), reg_domain(url_b)
    return bool(da and db and da == db)


def is_blocked_url(url: str, blocked_hosts: set[str]) -> bool:
    host = url_host(url)
    if not host:
        return True
    rd = reg_domain(url)
    for bh in blocked_hosts:
        bh = bh.lower().strip()
        if host == bh or host.endswith("." + bh) or rd == bh:
            return True
    return False


def normalize_org_name(name: str) -> str:
    s = (name or "").lower()
    s = re.sub(r"[^a-z0-9\s]", " ", s)
    s = LEGAL_SUFFIX_RE.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def clean_text(raw: str, max_len: int = 320) -> str:
    if not raw:
        return ""
    text = html.unescape(re.sub(r"<[^>]+>", " ", raw))
    text = re.sub(r"\s+", " ", text).strip()
    if len(text) > max_len:
        text = text[: max_len - 1].rstrip() + "…"
    return text


def parse_date_str(raw: str) -> str:
    """Parse RFC 2822, ISO 8601, or US textual date to YYYY-MM-DD, else ''."""
    s = (raw or "").strip()
    if not s:
        return ""
    m = re.search(r"(?<!\d)(20\d{2}|19\d{2})[-/](\d{1,2})[-/](\d{1,2})(?!\d)", s)
    if m:
        y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    try:
        parsed_dt = email.utils.parsedate_to_datetime(s)
        if parsed_dt is not None:
            return parsed_dt.date().isoformat()
    except (TypeError, ValueError, IndexError):
        pass
    m2 = re.search(
        r"\b(Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?|"
        r"Jul(?:y)?|Aug(?:ust)?|Sep(?:t(?:ember)?)?|Oct(?:ober)?|Nov(?:ember)?|"
        r"Dec(?:ember)?)\.?\s+(\d{1,2})(?:st|nd|rd|th)?,?\s+(20\d{2}|19\d{2})\b",
        s,
        re.I,
    )
    if m2:
        months = {
            "jan": 1, "feb": 2, "mar": 3, "apr": 4, "may": 5, "jun": 6,
            "jul": 7, "aug": 8, "sep": 9, "oct": 10, "nov": 11, "dec": 12,
        }
        mo = months[m2.group(1)[:3].lower()]
        d, y = int(m2.group(2)), int(m2.group(3))
        if 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    m3 = re.search(r"\b(\d{1,2})/(\d{1,2})/(20\d{2})\b", s)
    if m3:
        mo, d, y = int(m3.group(1)), int(m3.group(2)), int(m3.group(3))
        if 1 <= mo <= 12 and 1 <= d <= 31:
            return f"{y:04d}-{mo:02d}-{d:02d}"
    return ""


# ---------------------------------------------------------------------------
# Rules loading & validation
# ---------------------------------------------------------------------------

def load_rules(path: str = DEFAULT_RULES_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        rules = json.load(f)
    return rules


def compile_rules(rules: dict) -> dict:
    errors: list[str] = []
    blocked = {h.lower().strip() for h in rules.get("blocked_hosts", []) if h.strip()}
    for mandatory in ("linkedin.com", "plasticsnews.com", "rubbernews.com", "dnb.com", "zoominfo.com"):
        if mandatory not in blocked:
            errors.append(f"Mandatory blocked_host missing (AGENTS.md §4-§5): {mandatory}")

    marcom_compiled = []
    for cat in rules.get("marcom_categories", []):
        pats = []
        for pat in cat.get("keywords", []):
            try:
                pats.append(re.compile(pat, re.I))
            except re.error as exc:
                errors.append(f"Invalid regex in marcom_categories[{cat.get('id')}]: {pat!r} ({exc})")
        marcom_compiled.append({**cat, "_regexes": pats})
    marcom_compiled.sort(key=lambda c: c.get("priority", 99))

    atlas_compiled = []
    for sig in rules.get("atlas_signals", []):
        pats = []
        for pat in sig.get("keywords", []):
            try:
                pats.append(re.compile(pat, re.I))
            except re.error as exc:
                errors.append(f"Invalid regex in atlas_signals[{sig.get('id')}]: {pat!r} ({exc})")
        atlas_compiled.append({**sig, "_regexes": pats})

    noise_compiled = []
    for pat in rules.get("noise_exclusions", []):
        try:
            noise_compiled.append(re.compile(pat, re.I))
        except re.error as exc:
            errors.append(f"Invalid regex in noise_exclusions: {pat!r} ({exc})")

    return {
        "errors": errors,
        "blocked_hosts": blocked,
        "sec_form_types": list(rules.get("sec_form_types", ["8-K", "8-K/A", "10-K", "10-Q"])),
        "sec_8k_item_map": dict(rules.get("sec_8k_item_map", {})),
        "marcom_categories": marcom_compiled,
        "atlas_signals": atlas_compiled,
        "noise_exclusions": noise_compiled,
    }


# ---------------------------------------------------------------------------
# Canonical Atlas data loader (STRICTLY READ-ONLY)
# ---------------------------------------------------------------------------

def load_atlas_universe(
    repo_root: str = REPO_ROOT,
    extra_sources_csv: str | None = None,
    include_sec_parents: bool = False,
) -> dict[str, dict]:
    """Load all organizations enriched with PIC membership, site geography, and SEC CIKs."""
    pic_members: dict[str, dict] = {}
    members_path = os.path.join(repo_root, "data", "members.csv")
    if os.path.exists(members_path):
        with open(members_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if r.get("record_class", "").strip() == "organization" and oid:
                    pic_members[oid] = {
                        "display_name": (r.get("display_name") or "").strip(),
                        "member_tier": (r.get("member_tier") or "").strip(),
                    }

    pic18_orgs: set[str] = set()
    oh_site_orgs: set[str] = set()
    org_counties: dict[str, set[str]] = {}
    for site_path in sorted(glob.glob(os.path.join(repo_root, "data", "sites_*.csv"))):
        with open(site_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                st = (r.get("operating_status") or r.get("status") or "").strip()
                tier = (r.get("verification_tier") or "").strip()
                state = (r.get("state") or "").strip().upper()
                county = (r.get("county") or "").replace(" County", "").strip()
                if st == "active" and tier in ("A", "B", "C") and oid:
                    if state == "OH":
                        oh_site_orgs.add(oid)
                        if county:
                            org_counties.setdefault(oid, set()).add(county)
                        if county in PIC18_COUNTIES:
                            pic18_orgs.add(oid)

    sec_ciks: dict[str, list[dict]] = {}
    reg_path = os.path.join(repo_root, "data", "registry_links.csv")
    if os.path.exists(reg_path):
        with open(reg_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                reg = (r.get("registry") or "").strip()
                oid = (r.get("org_id") or "").strip()
                rid = (r.get("registry_id") or "").strip()
                if not oid or not rid:
                    continue
                if reg == "SEC_CIK" or (include_sec_parents and reg == "SEC_CIK_PARENT_FILER"):
                    sec_ciks.setdefault(oid, []).append({
                        "registry": reg,
                        "cik": rid,
                        "match_basis": (r.get("match_basis") or "").strip(),
                    })

    orgs: dict[str, dict] = {}
    for org_path in sorted(glob.glob(os.path.join(repo_root, "data", "organizations_*.csv"))):
        with open(org_path, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                if not oid:
                    continue
                hq_state = (r.get("hq_state") or "").strip().upper()
                watch = (r.get("monitor_watch") or "").strip().lower() == "true"
                is_member = oid in pic_members
                in_pic18 = oid in pic18_orgs
                in_oh = oid in oh_site_orgs or hq_state == "OH"
                if is_member:
                    ptier = "PIC_MEMBER"
                elif watch:
                    ptier = "WATCH_FLAGGED"
                elif in_pic18:
                    ptier = "PIC_18"
                elif in_oh:
                    ptier = "OHIO"
                else:
                    ptier = "NATIONAL"

                orgs[oid] = {
                    "org_id": oid,
                    "legal_name": (r.get("legal_name") or "").strip(),
                    "trade_names": (r.get("trade_names") or "").strip(),
                    "display_name": pic_members[oid]["display_name"] if is_member else (r.get("legal_name") or "").strip(),
                    "status": (r.get("status") or "").strip(),
                    "verification_tier": (r.get("verification_tier") or "").strip(),
                    "hq_city": (r.get("hq_city") or "").strip(),
                    "hq_state": hq_state,
                    "website": (r.get("website") or "").strip(),
                    "newsroom_url": (r.get("newsroom_url") or "").strip(),
                    "newsroom_feed_url": (r.get("newsroom_feed_url") or "").strip(),
                    "monitor_watch": watch,
                    "liveness_signal": (r.get("liveness_signal") or "").strip(),
                    "last_activity_evidence_date": (r.get("last_activity_evidence_date") or "").strip(),
                    "is_pic_member": is_member,
                    "member_tier": pic_members[oid]["member_tier"] if is_member else "",
                    "in_pic18": in_pic18,
                    "in_ohio": in_oh,
                    "oh_counties": sorted(org_counties.get(oid, set())),
                    "priority_tier": ptier,
                    "priority_rank": PRIORITY_ORDER[ptier],
                    "sec_ciks": sec_ciks.get(oid, []),
                    "shard": os.path.relpath(org_path, repo_root),
                    "extra_source": False,
                }

    # Optional overlay from a review packet (in-memory only; never edits data/)
    if extra_sources_csv and os.path.exists(extra_sources_csv):
        eco_map: dict[str, dict] = {}
        eco_path = os.path.join(repo_root, "data", "ecosystem.csv")
        if os.path.exists(eco_path):
            with open(eco_path, newline="", encoding="utf-8") as ef:
                for er in csv.DictReader(ef):
                    eco_map[(er.get("org_id") or "").strip()] = er
        with open(extra_sources_csv, newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                oid = (r.get("org_id") or "").strip()
                nr = (r.get("proposed_newsroom_url") or r.get("newsroom_url") or "").strip()
                fd = (r.get("proposed_feed_url") or r.get("newsroom_feed_url") or "").strip()
                if oid in orgs:
                    if nr and not orgs[oid]["newsroom_url"]:
                        if same_reg_domain(nr, orgs[oid]["website"]):
                            orgs[oid]["newsroom_url"] = nr
                            orgs[oid]["extra_source"] = True
                    if fd and not orgs[oid]["newsroom_feed_url"]:
                        orgs[oid]["newsroom_feed_url"] = fd
                        orgs[oid]["extra_source"] = True
                elif oid in eco_map and (nr or fd):
                    er = eco_map[oid]
                    site = (er.get("website") or r.get("website") or "").strip()
                    valid_nr = nr if (nr and site and same_reg_domain(nr, site)) else ""
                    if not (valid_nr or fd):
                        continue
                    orgs[oid] = {
                        "org_id": oid,
                        "legal_name": (er.get("legal_name") or r.get("display_name") or oid).strip(),
                        "trade_names": "",
                        "display_name": (r.get("display_name") or er.get("legal_name") or oid).strip(),
                        "status": "active",
                        "verification_tier": (er.get("verification_tier") or "B").strip(),
                        "hq_city": (er.get("hq_city") or "").strip(),
                        "hq_state": (er.get("hq_state") or "OH").strip().upper(),
                        "website": site,
                        "newsroom_url": valid_nr,
                        "newsroom_feed_url": fd,
                        "monitor_watch": False,
                        "liveness_signal": "",
                        "last_activity_evidence_date": "",
                        "is_pic_member": True,
                        "member_tier": "Ecosystem Member",
                        "in_pic18": True,
                        "in_ohio": True,
                        "oh_counties": [],
                        "priority_tier": "PIC_MEMBER",
                        "priority_rank": PRIORITY_ORDER["PIC_MEMBER"],
                        "sec_ciks": [],
                        "shard": "data/ecosystem.csv",
                        "extra_source": True,
                    }

    return orgs


def filter_cohort(orgs: dict[str, dict], cohort: str, org_ids: list[str] | None = None) -> list[dict]:
    if org_ids:
        wanted = {x.strip() for x in org_ids if x.strip()}
        selected = [orgs[oid] for oid in wanted if oid in orgs]
    else:
        selected = []
        for o in orgs.values():
            if o["status"] not in ("active", ""):
                continue
            if cohort == "pic-members" and o["is_pic_member"]:
                selected.append(o)
            elif cohort == "watch" and (o["monitor_watch"] or o["is_pic_member"]):
                selected.append(o)
            elif cohort == "pic-18" and (o["is_pic_member"] or o["in_pic18"] or o["monitor_watch"]):
                selected.append(o)
            elif cohort == "ohio" and (o["is_pic_member"] or o["in_ohio"] or o["monitor_watch"]):
                selected.append(o)
            elif cohort == "all":
                selected.append(o)
    selected.sort(key=lambda o: (o["priority_rank"], o["display_name"].lower(), o["org_id"]))
    return selected


# ---------------------------------------------------------------------------
# Polite HTTP fetcher (per-host spacing, blocked-host refusal, no CAPTCHA bypass)
# ---------------------------------------------------------------------------

class PoliteFetcher:
    def __init__(
        self,
        blocked_hosts: set[str],
        timeout: float = 12.0,
        per_host_delay: float = 0.35,
    ) -> None:
        self.blocked_hosts = blocked_hosts
        self.timeout = timeout
        self.per_host_delay = per_host_delay
        self._lock = threading.Lock()
        self._last_host_ts: dict[str, float] = {}

    def _pace(self, host: str) -> None:
        delay = max(self.per_host_delay, 0.22 if host.endswith("sec.gov") else 0.0)
        with self._lock:
            now = time.monotonic()
            prev = self._last_host_ts.get(host, 0.0)
            wait = delay - (now - prev)
            if wait > 0:
                self._last_host_ts[host] = prev + delay
            else:
                self._last_host_ts[host] = now
        if wait > 0:
            time.sleep(wait)

    def fetch(self, url: str, accept: str | None = None) -> dict:
        url = (url or "").strip()
        if not url:
            return {
                "ok": False,
                "status": 0,
                "final_url": "",
                "content_type": "",
                "body": b"",
                "error": "empty_url",
            }
        if "://" not in url and not re.match(r"^[a-zA-Z][a-zA-Z0-9+.-]*:", url):
            url = "https://" + url.lstrip("/")
        scheme = urllib.parse.urlparse(url).scheme.lower()
        if scheme not in ("http", "https"):
            return {
                "ok": False,
                "status": 0,
                "final_url": url,
                "content_type": "",
                "body": b"",
                "error": f"unsupported_scheme:{scheme}",
            }
        if is_blocked_url(url, self.blocked_hosts):
            return {
                "ok": False,
                "status": 0,
                "final_url": url,
                "content_type": "",
                "body": b"",
                "error": "blocked_host_policy",
            }
        host = url_host(url) or ""
        self._pace(host)
        ua = SEC_USER_AGENT if host.endswith("sec.gov") else USER_AGENT
        headers = {
            "User-Agent": ua,
            "Accept": accept or "application/rss+xml, application/atom+xml, application/xml, text/xml, text/html;q=0.9, */*;q=0.5",
            "Accept-Language": "en-US,en;q=0.8",
        }
        req = urllib.request.Request(url, headers=headers, method="GET")
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                final_url = resp.geturl()
                if is_blocked_url(final_url, self.blocked_hosts):
                    return {
                        "ok": False,
                        "status": resp.status,
                        "final_url": final_url,
                        "content_type": resp.headers.get("Content-Type", ""),
                        "body": b"",
                        "error": "redirected_to_blocked_host",
                    }
                body = resp.read(MAX_BODY_BYTES)
                ctype = resp.headers.get("Content-Type", "")
                if resp.status == 200 and _looks_like_bot_wall(body, ctype):
                    return {
                        "ok": False,
                        "status": resp.status,
                        "final_url": final_url,
                        "content_type": ctype,
                        "body": b"",
                        "error": "bot_wall_challenge",
                    }
                return {
                    "ok": True,
                    "status": resp.status,
                    "final_url": final_url,
                    "content_type": ctype,
                    "body": body,
                    "error": "",
                }
        except urllib.error.HTTPError as exc:
            err = "blocked_or_bot_wall" if exc.code in (401, 403, 429) else f"http_{exc.code}"
            return {
                "ok": False,
                "status": exc.code,
                "final_url": getattr(exc, "url", url) or url,
                "content_type": "",
                "body": b"",
                "error": err,
            }
        except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
            return {
                "ok": False,
                "status": 0,
                "final_url": url,
                "content_type": "",
                "body": b"",
                "error": f"network_error:{type(exc).__name__}",
            }


def _looks_like_bot_wall(body: bytes, content_type: str) -> bool:
    if "xml" in content_type.lower() or "json" in content_type.lower():
        return False
    snippet = body[:8192].decode("utf-8", errors="ignore")
    return bool(BOT_WALL_RE.search(snippet))


# ---------------------------------------------------------------------------
# Parsers: RSS 2.0 / Atom 1.0 / RDF 1.0, HTML Newsroom, SEC EDGAR, WARN CSV
# ---------------------------------------------------------------------------

def _local_tag(tag: str) -> str:
    return tag.rsplit("}", 1)[-1].lower() if "}" in tag else tag.lower()


def parse_feed_xml(xml_bytes: bytes, feed_url: str) -> tuple[str, list[dict], str]:
    """
    Parse RSS 2.0, Atom 1.0, or RDF/RSS 1.0 XML bytes.
    Returns (feed_type, items, error_msg).
    """
    text = xml_bytes.decode("utf-8", errors="replace").lstrip("\ufeff \t\r\n")
    if not text or not text.startswith("<"):
        return ("not_xml", [], "non_xml_payload")
    if text[:400].lower().startswith("<!doctype html") or "<html" in text[:400].lower():
        return ("html_not_feed", [], "html_returned_for_feed")

    try:
        root = ET.fromstring(text)
    except ET.ParseError:
        # Mild recovery for bare unescaped '&' in older CMS feeds
        fixed = re.sub(r"&(?!amp;|lt;|gt;|quot;|apos;|#\d+;|#x[0-9a-fA-F]+;)", "&amp;", text)
        try:
            root = ET.fromstring(fixed)
        except ET.ParseError as exc:
            return ("invalid_xml", [], f"xml_parse_error:{exc}")

    root_tag = _local_tag(root.tag)
    items: list[dict] = []

    if root_tag == "feed":
        feed_type = "atom"
        for entry in root:
            if _local_tag(entry.tag) != "entry":
                continue
            title = ""
            link = ""
            published = ""
            summary = ""
            for child in entry:
                ct = _local_tag(child.tag)
                if ct == "title" and not title:
                    title = clean_text("".join(child.itertext()), 240)
                elif ct == "link":
                    rel = (child.attrib.get("rel") or "alternate").lower()
                    href = (child.attrib.get("href") or "").strip()
                    if href and (rel == "alternate" or not link):
                        link = urllib.parse.urljoin(feed_url, href)
                elif ct in ("published", "updated", "date") and not published:
                    published = parse_date_str("".join(child.itertext()))
                elif ct in ("summary", "content") and not summary:
                    summary = clean_text("".join(child.itertext()), 320)
            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "published_date": published,
                    "excerpt": summary,
                })
    elif root_tag in ("rss", "rdf"):
        feed_type = "rss2" if root_tag == "rss" else "rdf"
        nodes = [el for el in root.iter() if _local_tag(el.tag) == "item"]
        for item in nodes:
            title = ""
            link = ""
            published = ""
            summary = ""
            for child in item:
                ct = _local_tag(child.tag)
                if ct == "title" and not title:
                    title = clean_text("".join(child.itertext()), 240)
                elif ct == "link" and not link:
                    href = ("".join(child.itertext()) or child.attrib.get("href") or "").strip()
                    if href:
                        link = urllib.parse.urljoin(feed_url, href)
                elif ct in ("pubdate", "date", "published", "updated") and not published:
                    published = parse_date_str("".join(child.itertext()))
                elif ct in ("description", "encoded", "summary") and not summary:
                    summary = clean_text("".join(child.itertext()), 320)
            if title and link:
                items.append({
                    "title": title,
                    "url": link,
                    "published_date": published,
                    "excerpt": summary,
                })
    else:
        return (f"unknown_xml:{root_tag}", [], f"unexpected_root:{root_tag}")

    return (feed_type, items, "")


class _NewsroomHTMLParser(HTMLParser):
    """Lightweight stdlib HTML parser for RSS discovery, JSON-LD, and newsroom links."""

    def __init__(self, base_url: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base_url = base_url
        self.title = ""
        self._in_title = False
        self.alternate_feeds: list[dict] = []
        self.json_ld_blocks: list[str] = []
        self._in_json_ld = False
        self._json_ld_buf: list[str] = []
        self.links: list[dict] = []
        self._in_a = False
        self._a_href = ""
        self._a_text: list[str] = []
        self._recent_text: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        t = tag.lower()
        ad = {k.lower(): (v or "") for k, v in attrs}
        if t == "title":
            self._in_title = True
        elif t == "link":
            rel = ad.get("rel", "").lower()
            ltype = ad.get("type", "").lower()
            href = ad.get("href", "").strip()
            if (
                "alternate" in rel
                and href
                and ("rss" in ltype or "atom" in ltype or "xml" in ltype)
                and "oembed" not in ltype
                and "oembed" not in href.lower()
                and "comments/feed" not in href.lower()
            ):
                self.alternate_feeds.append({
                    "url": urllib.parse.urljoin(self.base_url, href),
                    "type": ltype,
                    "title": ad.get("title", "").strip(),
                })
        elif t == "script":
            stype = ad.get("type", "").lower()
            if "ld+json" in stype:
                self._in_json_ld = True
                self._json_ld_buf = []
        elif t == "a":
            href = ad.get("href", "").strip()
            if href and not href.startswith(("#", "javascript:", "mailto:", "tel:")):
                self._in_a = True
                self._a_href = urllib.parse.urljoin(self.base_url, href)
                self._a_text = []

    def handle_endtag(self, tag: str) -> None:
        t = tag.lower()
        if t == "title":
            self._in_title = False
        elif t == "script" and self._in_json_ld:
            self._in_json_ld = False
            raw = "".join(self._json_ld_buf).strip()
            if raw:
                self.json_ld_blocks.append(raw)
        elif t == "a" and self._in_a:
            self._in_a = False
            txt = clean_text(" ".join(self._a_text), 200)
            context = clean_text(" ".join(self._recent_text[-4:]), 220)
            if txt and self._a_href:
                self.links.append({
                    "url": self._a_href,
                    "text": txt,
                    "context": context,
                })

    def handle_data(self, data: str) -> None:
        if self._in_title:
            self.title += data
        if self._in_json_ld:
            self._json_ld_buf.append(data)
        if self._in_a:
            self._a_text.append(data)
        s = data.strip()
        if s:
            self._recent_text.append(s)
            if len(self._recent_text) > 12:
                self._recent_text = self._recent_text[-12:]


def parse_html_newsroom(html_bytes: bytes, page_url: str) -> dict:
    """
    Extract autodiscovered RSS/Atom feeds, JSON-LD NewsArticles, and dated own-domain
    headline links from an HTML newsroom page.
    """
    text = html_bytes.decode("utf-8", errors="replace")
    parser = _NewsroomHTMLParser(page_url)
    try:
        parser.feed(text)
    except Exception:
        pass

    page_domain = reg_domain(page_url)
    items: list[dict] = []
    seen_item_urls: set[str] = set()

    # 1. Structured JSON-LD extraction
    def _walk_jsonld(obj: object) -> None:
        if isinstance(obj, list):
            for el in obj:
                _walk_jsonld(el)
        elif isinstance(obj, dict):
            typ = obj.get("@type", "")
            types = typ if isinstance(typ, list) else [typ]
            if any(str(t) in ("NewsArticle", "Article", "BlogPosting", "PressRelease") for t in types):
                hl = clean_text(str(obj.get("headline") or obj.get("name") or ""), 240)
                u = str(obj.get("url") or "").strip()
                if not u and isinstance(obj.get("mainEntityOfPage"), dict):
                    u = str(obj["mainEntityOfPage"].get("@id") or "").strip()
                if not u and isinstance(obj.get("mainEntityOfPage"), str):
                    u = obj["mainEntityOfPage"].strip()
                if hl and u:
                    full_u = urllib.parse.urljoin(page_url, u)
                    if full_u not in seen_item_urls:
                        seen_item_urls.add(full_u)
                        items.append({
                            "title": hl,
                            "url": full_u,
                            "published_date": parse_date_str(str(obj.get("datePublished") or obj.get("dateModified") or "")),
                            "excerpt": clean_text(str(obj.get("description") or ""), 300),
                        })
            for v in obj.values():
                if isinstance(v, (dict, list)):
                    _walk_jsonld(v)

    for block in parser.json_ld_blocks:
        try:
            _walk_jsonld(json.loads(block))
        except Exception:
            continue

    # 2. Dated headline anchor extraction (same registrable domain, newsroom-like paths)
    for lnk in parser.links:
        u = lnk["url"]
        txt = lnk["text"]
        if u in seen_item_urls or u.rstrip("/") == page_url.rstrip("/"):
            continue
        if reg_domain(u) != page_domain:
            continue
        if len(txt) < 24 or len(txt.split()) < 4:
            continue
        dt_str = parse_date_str(lnk["context"]) or parse_date_str(u)
        path = urllib.parse.urlparse(u).path
        looks_like_article = bool(NEWSROOM_LINK_RE.search(path)) and path.count("/") >= 2
        if dt_str or looks_like_article:
            seen_item_urls.add(u)
            items.append({
                "title": txt,
                "url": u,
                "published_date": dt_str,
                "excerpt": "",
            })
            if len(items) >= 15:
                break

    # 3. Same-domain candidate newsroom nav links (sorted: shallow index pages first)
    nav_scored: list[tuple[int, int, str]] = []
    seen_nav: set[str] = set()
    index_slugs = {
        "news", "newsroom", "news-events", "news-and-events", "press",
        "press-releases", "press-release", "press-room", "media",
        "media-center", "announcements", "blog", "insights", "updates",
    }
    for lnk in parser.links:
        u = lnk["url"].split("#", 1)[0]
        parsed = urllib.parse.urlparse(u)
        if reg_domain(u) != page_domain:
            continue
        if parsed.scheme not in ("http", "https"):
            continue
        path = parsed.path or "/"
        segs = [s for s in path.split("/") if s]
        if not (1 <= len(segs) <= 3):
            continue
        last_seg = segs[-1].lower().rstrip(".html").rstrip(".htm")
        # Skip single-article paths containing dates or long hyphenated slugs (> 3 hyphens)
        if re.search(r"20\d{2}|(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)\d{2}", last_seg):
            continue
        if last_seg.count("-") >= 3 and last_seg not in index_slugs:
            continue
        if NEWSROOM_LINK_RE.search(path) or re.search(
            r"\b(news|newsroom|press|media|blog|announcements)\b", lnk["text"], re.I
        ):
            clean_u = f"{parsed.scheme}://{parsed.netloc}/{ '/'.join(segs) }"
            if clean_u not in seen_nav:
                seen_nav.add(clean_u)
                is_exact_index = 0 if last_seg in index_slugs else 1
                nav_scored.append((is_exact_index, len(segs), clean_u))
    nav_scored.sort(key=lambda t: (t[0], t[1], len(t[2])))
    nav_candidates = [t[2] for t in nav_scored]

    return {
        "page_title": clean_text(parser.title, 180),
        "alternate_feeds": parser.alternate_feeds,
        "items": items,
        "newsroom_nav_candidates": nav_candidates[:8],
    }


def check_a11_047_domain_overlap(items: list[dict], org_website: str, newsroom_url: str) -> str:
    """
    Blind Audit 11 (A11-047) check: measure how many parsed feed item URLs sit on
    the organization's own registrable domain.
    """
    if not items:
        return "no_items"
    target_domains = {d for d in (reg_domain(org_website), reg_domain(newsroom_url)) if d}
    if not target_domains:
        return "no_target_domain"
    matched = sum(1 for it in items if reg_domain(it.get("url", "")) in target_domains)
    ratio = matched / len(items)
    if ratio == 0.0:
        return f"domain_mismatch (0/{len(items)})"
    if ratio < 0.5:
        return f"partial_match ({matched}/{len(items)})"
    return f"ok ({matched}/{len(items)})"


def parse_sec_submissions_json(
    payload_bytes: bytes,
    cik: str,
    form_types: list[str],
    since_date: str,
    sec_8k_item_map: dict,
) -> list[dict]:
    """Parse official SEC EDGAR submissions JSON for recent 8-K/10-K/10-Q filings."""
    data = json.loads(payload_bytes.decode("utf-8", errors="replace"))
    recent = (data.get("filings") or {}).get("recent") or {}
    forms = recent.get("form") or []
    dates = recent.get("filingDate") or []
    accessions = recent.get("accessionNumber") or []
    prim_docs = recent.get("primaryDocument") or []
    descs = recent.get("primaryDocDescription") or []
    items_col = recent.get("items") or []

    allowed = set(form_types)
    cik_num = str(int(re.sub(r"\D", "", cik) or "0"))
    out: list[dict] = []
    for i in range(min(len(forms), len(dates), len(accessions))):
        form = str(forms[i]).strip()
        fdate = str(dates[i]).strip()
        if form not in allowed:
            continue
        if since_date and fdate and fdate < since_date:
            continue
        acc = str(accessions[i]).strip()
        acc_nodash = acc.replace("-", "")
        pdoc = str(prim_docs[i]).strip() if i < len(prim_docs) else ""
        pdesc = str(descs[i]).strip() if i < len(descs) else ""
        raw_items = items_col[i] if i < len(items_col) else []
        if isinstance(raw_items, str):
            item_codes = [x.strip() for x in re.split(r"[,;\s]+", raw_items) if x.strip()]
        else:
            item_codes = [str(x).strip() for x in (raw_items or []) if str(x).strip()]

        item_labels = [
            f"{code} ({sec_8k_item_map[code]['label']})" if code in sec_8k_item_map else code
            for code in item_codes
        ]
        url = (
            f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_nodash}/{pdoc}"
            if pdoc
            else f"https://www.sec.gov/Archives/edgar/data/{cik_num}/{acc_nodash}/"
        )
        title = f"SEC Form {form}" + (f" — Items {', '.join(item_codes)}" if item_codes else "")
        excerpt = "; ".join(item_labels) if item_labels else (pdesc or f"Filed {fdate} under CIK {cik}")
        out.append({
            "title": title,
            "url": url,
            "published_date": fdate,
            "excerpt": excerpt,
            "sec_form": form,
            "sec_items": item_codes,
        })
    return out


def parse_warn_csv(warn_csv_path: str, orgs: dict[str, dict], since_date: str = "") -> list[dict]:
    """
    Read a state WARN notice CSV and match employer names against Atlas organizations.
    Per AGENTS.md §3: WARN is an announcement only and NEVER auto-changes status.
    """
    if not warn_csv_path or not os.path.exists(warn_csv_path):
        return []

    # Build normalized name index (legal_name + semicolon-separated trade_names)
    name_index: dict[str, list[dict]] = {}
    for o in orgs.values():
        keys = {normalize_org_name(o["legal_name"])}
        for tn in re.split(r"[;|]", o.get("trade_names", "")):
            nk = normalize_org_name(tn)
            if nk:
                keys.add(nk)
        for k in keys:
            if len(k) >= 4:
                name_index.setdefault(k, []).append(o)

    def _pick(row: dict, *candidates: str) -> str:
        lower_map = {k.lower().strip(): (v or "").strip() for k, v in row.items() if k}
        for c in candidates:
            for k, v in lower_map.items():
                if c in k and v:
                    return v
        return ""

    matches: list[dict] = []
    with open(warn_csv_path, newline="", encoding="utf-8-sig") as f:
        for idx, r in enumerate(csv.DictReader(f), 2):
            company = _pick(r, "company", "employer", "business", "organization")
            if not company:
                continue
            nk = normalize_org_name(company)
            candidates = name_index.get(nk, [])
            if not candidates:
                continue
            notice_date = parse_date_str(_pick(r, "notice", "received", "warn date", "date"))
            if since_date and notice_date and notice_date < since_date:
                continue
            eff_date = parse_date_str(_pick(r, "effective", "layoff", "closure date"))
            city = _pick(r, "city", "location")
            county = _pick(r, "county")
            state = _pick(r, "state") or "OH"
            affected = _pick(r, "employee", "affected", "workers", "number")
            action_type = _pick(r, "type", "closure", "action") or "WARN Notice"
            for org in candidates:
                matches.append({
                    "org": org,
                    "source_type": "warn_csv",
                    "title": f"WARN Notice ({state}): {company} — {action_type}",
                    "url": f"file://{os.path.abspath(warn_csv_path)}#row-{idx}",
                    "published_date": notice_date or eff_date,
                    "excerpt": (
                        f"Employer: {company}; Location: {city}, {county} ({state}); "
                        f"Affected: {affected or 'not stated'}; Effective: {eff_date or 'not stated'}. "
                        "WARN alone settles nothing (AGENTS.md §3)."
                    ),
                })
    return matches


# ---------------------------------------------------------------------------
# Two-Lane Deterministic Classifier (Zero LLM cost)
# ---------------------------------------------------------------------------

def classify_item(item: dict, compiled_rules: dict, org: dict) -> dict | None:
    """
    Classify one announcement into Lane A (marcom_category) and/or Lane B (atlas_signals).
    Returns None if the item matches noise_exclusions.
    """
    title = item.get("title", "")
    excerpt = item.get("excerpt", "")
    blob = f"{title} {excerpt}".strip()

    for noise_re in compiled_rules["noise_exclusions"]:
        if noise_re.search(title):
            return None

    # Lane A — Marcom Category
    marcom_cat_id = "general_news"
    marcom_cat_label = "General Company News"
    marcom_hits: list[str] = []
    for cat in compiled_rules["marcom_categories"]:
        hits = [rx.pattern for rx in cat["_regexes"] if rx.search(blob)]
        if hits:
            marcom_cat_id = cat["id"]
            marcom_cat_label = cat["label"]
            marcom_hits = hits[:3]
            break

    # Lane B — Atlas Maintenance Signals
    atlas_matches: list[dict] = []
    source_type = item.get("source_type", "rss_feed")

    if source_type == "warn_csv":
        atlas_matches.append({
            "id": "closure_layoff_warn",
            "label": "Closure / Layoff / WARN",
            "recommended_action": (
                "Queue status/liveness verification; require dated outcome record + "
                "Form 5500 check before any REJECT/closure (AGENTS.md §2.8 & §3). WARN alone settles nothing."
            ),
        })
    elif source_type == "sec_edgar":
        sec_items = item.get("sec_items") or []
        imap = compiled_rules["sec_8k_item_map"]
        seen_sig: set[str] = set()
        for code in sec_items:
            info = imap.get(code)
            if info and info["atlas_signal"] not in seen_sig:
                seen_sig.add(info["atlas_signal"])
                atlas_matches.append({
                    "id": info["atlas_signal"],
                    "label": f"SEC 8-K Item {code}: {info['label']}",
                    "recommended_action": f"Inspect SEC 8-K Item {code} filing for Atlas record impact (M&A, closure, or HQ/site change).",
                })
                if marcom_cat_id == "general_news" and info.get("marcom_category"):
                    marcom_cat_id = info["marcom_category"]
                    for cat in compiled_rules["marcom_categories"]:
                        if cat["id"] == marcom_cat_id:
                            marcom_cat_label = cat["label"]
                            break
        if not atlas_matches and item.get("sec_form") in ("8-K", "8-K/A"):
            atlas_matches.append({
                "id": "sec_material_event",
                "label": "SEC 8-K Material Event",
                "recommended_action": "Inspect SEC 8-K filing for M&A, restructuring, or facility changes.",
            })
    else:
        for sig in compiled_rules["atlas_signals"]:
            if any(rx.search(blob) for rx in sig["_regexes"]):
                atlas_matches.append({
                    "id": sig["id"],
                    "label": sig["label"],
                    "recommended_action": sig["recommended_action"],
                })

    # Watch-flagged orgs ALWAYS emit a liveness lead when a new dated post appears
    if org.get("monitor_watch") and not atlas_matches and item.get("published_date"):
        atlas_matches.append({
            "id": "liveness_activity",
            "label": "Watch-Flagged Liveness Signal",
            "recommended_action": "Org has monitor_watch=true; review dated release for liveness/status refresh.",
        })

    # Include in Marcom Digest unless it's a pure WARN notice or pure routine 10-Q/10-K filing
    include_marcom = source_type != "warn_csv" and not (
        source_type == "sec_edgar" and item.get("sec_form") in ("10-Q",)
    )

    uid_src = f"{org['org_id']}|{item.get('url', '')}|{title.lower()}"
    item_key = hashlib.sha256(uid_src.encode("utf-8")).hexdigest()[:16]

    return {
        "item_key": item_key,
        "org_id": org["org_id"],
        "org_name": org["display_name"],
        "legal_name": org["legal_name"],
        "hq_state": org["hq_state"],
        "priority_tier": org["priority_tier"],
        "priority_rank": org["priority_rank"],
        "member_tier": org["member_tier"],
        "monitor_watch": org["monitor_watch"],
        "current_status": org["status"],
        "source_type": source_type,
        "published_date": item.get("published_date", ""),
        "title": title,
        "url": item.get("url", ""),
        "excerpt": excerpt,
        "include_marcom": include_marcom,
        "marcom_category": marcom_cat_id,
        "marcom_category_label": marcom_cat_label,
        "marcom_hits": marcom_hits,
        "atlas_signals": atlas_matches,
    }


# ---------------------------------------------------------------------------
# Subcommand: coverage (zero-network readiness report)
# ---------------------------------------------------------------------------

def cmd_coverage(args: argparse.Namespace) -> int:
    orgs = load_atlas_universe(
        repo_root=args.repo_root,
        extra_sources_csv=args.extra_sources,
        include_sec_parents=args.include_sec_parents,
    )
    buckets = {k: {"total": 0, "website": 0, "newsroom": 0, "feed": 0, "sec": 0} for k in PRIORITY_ORDER}
    for o in orgs.values():
        if o["status"] not in ("active", ""):
            continue
        b = buckets[o["priority_tier"]]
        b["total"] += 1
        if o["website"]:
            b["website"] += 1
        if o["newsroom_url"]:
            b["newsroom"] += 1
        if o["newsroom_feed_url"]:
            b["feed"] += 1
        if o["sec_ciks"]:
            b["sec"] += 1

    if args.json:
        print(json.dumps(buckets, indent=2))
        return 0

    print("Polymer Industry Atlas — Signal Monitor Coverage Readiness (active orgs)")
    print("=" * 84)
    print(f"{'Priority Tier':<32} {'Orgs':>6} {'Website':>8} {'Newsroom':>10} {'RSS/Atom':>10} {'SEC CIK':>8}")
    print("-" * 84)
    tot = {"total": 0, "website": 0, "newsroom": 0, "feed": 0, "sec": 0}
    for k in PRIORITY_ORDER:
        b = buckets[k]
        for f in tot:
            tot[f] += b[f]
        print(
            f"{PRIORITY_LABELS[k]:<32} {b['total']:>6} {b['website']:>8} "
            f"{b['newsroom']:>10} {b['feed']:>10} {b['sec']:>8}"
        )
    print("-" * 84)
    print(
        f"{'TOTAL (active orgs)':<32} {tot['total']:>6} {tot['website']:>8} "
        f"{tot['newsroom']:>10} {tot['feed']:>10} {tot['sec']:>8}"
    )
    return 0


# ---------------------------------------------------------------------------
# Subcommand: validate-rules
# ---------------------------------------------------------------------------

def cmd_validate_rules(args: argparse.Namespace) -> int:
    rules = load_rules(args.rules)
    compiled = compile_rules(rules)
    if compiled["errors"]:
        for e in compiled["errors"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(
        f"PASS: {args.rules} — "
        f"{len(compiled['blocked_hosts'])} blocked_hosts, "
        f"{len(compiled['marcom_categories'])} marcom_categories, "
        f"{len(compiled['atlas_signals'])} atlas_signals, "
        f"{len(compiled['noise_exclusions'])} noise_exclusions."
    )
    return 0


# ---------------------------------------------------------------------------
# Subcommand: discover (polite <=6 fetches/org newsroom & RSS discovery)
# ---------------------------------------------------------------------------

def discover_for_org(org: dict, fetcher: PoliteFetcher, max_fetches: int = 6) -> dict:
    """Politely discover own-domain newsroom_url and RSS/Atom feed (<= max_fetches)."""
    fetches = 0
    oid = org["org_id"]
    site = org["website"]
    existing_nr = org["newsroom_url"]
    existing_fd = org["newsroom_feed_url"]

    result = {
        "org_id": oid,
        "display_name": org["display_name"],
        "priority_tier": org["priority_tier"],
        "website": site,
        "existing_newsroom_url": existing_nr,
        "existing_feed_url": existing_fd,
        "proposed_newsroom_url": "",
        "proposed_feed_url": "",
        "verdict": "NO_NEWSROOM_FOUND",
        "http_status": "",
        "fetches_used": 0,
        "feed_items_found": 0,
        "latest_item_date": "",
        "sample_headline": "",
        "a11_047_domain_check": "",
        "v58_same_domain": "",
        "notes": "",
    }

    if not site or not url_host(site):
        result["verdict"] = "NO_WEBSITE"
        return result

    start_url = existing_nr or site
    resp = fetcher.fetch(start_url)
    fetches += 1
    result["http_status"] = str(resp["status"])

    if not resp["ok"]:
        result["verdict"] = "BLOCKED_OR_BOT_WALL" if resp["error"] in ("blocked_or_bot_wall", "bot_wall_challenge") else "FETCH_ERROR"
        result["fetches_used"] = fetches
        result["notes"] = f"{start_url} -> {resp['error']} (HTTP {resp['status']})"
        return result

    final_base = resp["final_url"]
    parsed_home = parse_html_newsroom(resp["body"], final_base)
    found_nr = existing_nr
    found_fd = existing_fd
    feed_items: list[dict] = []
    notes: list[str] = []

    # Step A: Check autodiscovered <link rel="alternate"> feeds from homepage / existing newsroom
    if not found_fd:
        for alt in parsed_home["alternate_feeds"]:
            if fetches >= max_fetches:
                break
            au = alt["url"]
            if "comments/feed" in au.lower() or "oembed" in au.lower():
                continue
            fresp = fetcher.fetch(au)
            fetches += 1
            if fresp["ok"]:
                ftype, items, _ = parse_feed_xml(fresp["body"], fresp["final_url"])
                if ftype in ("rss2", "atom", "rdf") and items:
                    found_fd = fresp["final_url"]
                    feed_items = items
                    notes.append(f"autodiscovered_{ftype}:{len(items)}_items")
                    break

    # Step B: If newsroom_url missing, inspect nav candidates first, then standard path probes
    if not found_nr:
        candidates = list(parsed_home["newsroom_nav_candidates"])
        base_origin = f"{urllib.parse.urlparse(final_base).scheme}://{urllib.parse.urlparse(final_base).netloc}"
        for slug in NEWSROOM_PATH_PROBES:
            cu = base_origin + slug
            if cu not in candidates:
                candidates.append(cu)
        for cand in candidates:
            if fetches >= max_fetches:
                break
            if not same_reg_domain(cand, site):
                continue
            nresp = fetcher.fetch(cand)
            fetches += 1
            if not nresp["ok"]:
                continue
            if not same_reg_domain(nresp["final_url"], site):
                continue
            final_path = (urllib.parse.urlparse(nresp["final_url"]).path or "/").rstrip("/") or "/"
            home_path = (urllib.parse.urlparse(final_base).path or "/").rstrip("/") or "/"
            if final_path == "/" or final_path == home_path:
                continue
            ctype = nresp["content_type"].lower()
            if "html" not in ctype and ctype:
                continue
            nparsed = parse_html_newsroom(nresp["body"], nresp["final_url"])
            # Reject soft-404 pages
            if re.search(r"\b(404|page not found|not found)\b", nparsed["page_title"], re.I):
                continue
            found_nr = nresp["final_url"]
            notes.append(f"verified_newsroom_page:{len(nparsed['items'])}_items")
            if not result["sample_headline"] and nparsed["items"]:
                result["sample_headline"] = nparsed["items"][0]["title"]
                result["latest_item_date"] = nparsed["items"][0].get("published_date", "")
            # Check alternate feeds advertised on the newsroom page itself
            if not found_fd:
                for alt in nparsed["alternate_feeds"]:
                    if fetches >= max_fetches:
                        break
                    au = alt["url"]
                    if "comments/feed" in au.lower() or "oembed" in au.lower():
                        continue
                    fresp = fetcher.fetch(au)
                    fetches += 1
                    if fresp["ok"]:
                        ftype, items, _ = parse_feed_xml(fresp["body"], fresp["final_url"])
                        if ftype in ("rss2", "atom", "rdf") and items:
                            found_fd = fresp["final_url"]
                            feed_items = items
                            notes.append(f"newsroom_autodiscovered_{ftype}:{len(items)}_items")
                            break
            break

    # Step C: If feed still missing and budget remains, try common feed endpoints
    if not found_fd and fetches < max_fetches:
        base_origin = f"{urllib.parse.urlparse(final_base).scheme}://{urllib.parse.urlparse(final_base).netloc}"
        for slug in FEED_PATH_PROBES:
            if fetches >= max_fetches:
                break
            fresp = fetcher.fetch(base_origin + slug)
            fetches += 1
            if fresp["ok"]:
                ftype, items, _ = parse_feed_xml(fresp["body"], fresp["final_url"])
                if ftype in ("rss2", "atom", "rdf") and items:
                    found_fd = fresp["final_url"]
                    feed_items = items
                    notes.append(f"probed_{ftype}:{len(items)}_items")
                    break

    new_nr = found_nr if found_nr and found_nr != existing_nr else ""
    new_fd = found_fd if found_fd and found_fd != existing_fd else ""

    result["proposed_newsroom_url"] = new_nr
    result["proposed_feed_url"] = new_fd
    result["fetches_used"] = fetches
    if new_nr:
        result["v58_same_domain"] = "PASS" if same_reg_domain(new_nr, site) else "FAIL"
    if feed_items:
        result["feed_items_found"] = len(feed_items)
        dates = sorted([it["published_date"] for it in feed_items if it.get("published_date")], reverse=True)
        if dates:
            result["latest_item_date"] = dates[0]
        result["sample_headline"] = feed_items[0]["title"]
        result["a11_047_domain_check"] = check_a11_047_domain_overlap(feed_items, site, found_nr or site)

    if new_nr and new_fd:
        result["verdict"] = "FOUND_BOTH"
    elif new_nr:
        result["verdict"] = "FOUND_NEWSROOM_ONLY"
    elif new_fd:
        result["verdict"] = "FOUND_FEED_ONLY"
    else:
        result["verdict"] = "ALREADY_COMPLETE" if (existing_nr and existing_fd) else "NO_NEWSROOM_FOUND"
    result["notes"] = "; ".join(notes)
    return result


def cmd_discover(args: argparse.Namespace) -> int:
    rules = compile_rules(load_rules(args.rules))
    if rules["errors"]:
        for e in rules["errors"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    orgs = load_atlas_universe(repo_root=args.repo_root)
    targets = filter_cohort(orgs, args.cohort, args.org_ids)
    if args.missing_only:
        targets = [o for o in targets if not o["newsroom_url"] or not o["newsroom_feed_url"]]
    if args.limit > 0:
        targets = targets[: args.limit]

    fetcher = PoliteFetcher(rules["blocked_hosts"], timeout=args.timeout)
    rows: list[dict] = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
        futs = {pool.submit(discover_for_org, o, fetcher, args.max_fetches): o for o in targets}
        for fut in concurrent.futures.as_completed(futs):
            rows.append(fut.result())

    rows.sort(key=lambda r: (PRIORITY_ORDER.get(r["priority_tier"], 9), r["display_name"].lower()))
    os.makedirs(os.path.dirname(os.path.abspath(args.out)), exist_ok=True)
    fieldnames = [
        "org_id", "display_name", "priority_tier", "website",
        "existing_newsroom_url", "existing_feed_url",
        "proposed_newsroom_url", "proposed_feed_url",
        "verdict", "http_status", "fetches_used",
        "feed_items_found", "latest_item_date", "sample_headline",
        "a11_047_domain_check", "v58_same_domain", "notes",
    ]
    with open(args.out, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)

    verdicts: dict[str, int] = {}
    for r in rows:
        verdicts[r["verdict"]] = verdicts.get(r["verdict"], 0) + 1
    print(f"Discovery complete ({len(rows)} orgs) -> {args.out}")
    for k, v in sorted(verdicts.items()):
        print(f"  {k}: {v}")
    return 0


# ---------------------------------------------------------------------------
# Output writers (Markdown Digest, Self-Contained HTML Newsletter, RSS 2.0, CSVs)
# ---------------------------------------------------------------------------

def render_marcom_markdown(
    items: list[dict],
    summary: dict,
    run_date: str,
    since_date: str,
) -> str:
    marcom_items = [it for it in items if it["include_marcom"]]
    leads_count = sum(len(it["atlas_signals"]) for it in items)
    lines = [
        f"# Polymer Industry Cluster — Company News & Marcom Digest ({run_date})",
        "",
        f"> **Window:** `{since_date}` to `{run_date}` · **Marcom items:** `{len(marcom_items)}` · "
        f"**Atlas maintenance leads:** `{leads_count}` · **Sources polled:** `{summary['feeds_polled']}` feeds, "
        f"`{summary['html_newsrooms_polled']}` HTML newsrooms, `{summary['sec_filings_polled']}` SEC CIKs",
        "",
        "---",
        "",
    ]

    if not marcom_items:
        lines.append("_No new announcements matched the configured window and filters._")
        return "\n".join(lines) + "\n"

    # Quick Top Highlights (up to 8 prioritized non-general announcements)
    highlights = [
        it for it in marcom_items
        if it["marcom_category"] != "general_news" or it["priority_tier"] == "PIC_MEMBER"
    ][:8]
    if highlights:
        lines.append("## Top Highlights for Marcom / Social / Newsletter")
        lines.append("")
        for it in highlights:
            dt_tag = f"`{it['published_date']}` " if it["published_date"] else ""
            lines.append(
                f"- {dt_tag}**{it['org_name']}** ({PRIORITY_LABELS[it['priority_tier']]} · *{it['marcom_category_label']}*): "
                f"[{it['title']}]({it['url']})"
            )
        lines.append("")

    # Grouped by Priority Tier
    for ptier in PRIORITY_ORDER:
        tier_items = [it for it in marcom_items if it["priority_tier"] == ptier]
        if not tier_items:
            continue
        lines.append(f"## {PRIORITY_LABELS[ptier]} ({len(tier_items)})")
        lines.append("")
        for it in tier_items:
            dt_tag = it["published_date"] or "undated"
            lines.append(
                f"### {it['org_name']} — [{it['title']}]({it['url']})"
            )
            lines.append(
                f"- **Date:** {dt_tag} | **Category:** {it['marcom_category_label']} | "
                f"**Source:** `{it['source_type']}` | **Org ID:** `{it['org_id']}`"
            )
            if it["excerpt"]:
                lines.append(f"- {it['excerpt']}")
            lines.append("")

    return "\n".join(lines)


def render_marcom_html(
    items: list[dict],
    summary: dict,
    run_date: str,
    since_date: str,
) -> str:
    """Self-contained HTML newsletter (zero external CDNs; email-clean & browser-filterable)."""
    marcom_items = [it for it in items if it["include_marcom"]]
    atlas_leads = [it for it in items if it["atlas_signals"]]

    cards_html = []
    for it in marcom_items:
        dt_disp = html.escape(it["published_date"] or "Undated")
        cat_disp = html.escape(it["marcom_category_label"])
        tier_disp = html.escape(PRIORITY_LABELS[it["priority_tier"]])
        org_disp = html.escape(it["org_name"])
        title_disp = html.escape(it["title"])
        url_disp = html.escape(it["url"], quote=True)
        exc_disp = html.escape(it["excerpt"]) if it["excerpt"] else ""
        src_disp = html.escape(it["source_type"])
        cards_html.append(
            f'<article class="card" data-tier="{html.escape(it["priority_tier"])}" '
            f'data-cat="{html.escape(it["marcom_category"])}">'
            f'<div class="meta">'
            f'<span class="badge tier-{html.escape(it["priority_tier"].lower())}">{tier_disp}</span>'
            f'<span class="badge cat">{cat_disp}</span>'
            f'<span class="date">{dt_disp} · {src_disp}</span>'
            f'</div>'
            f'<h3><a href="{url_disp}" target="_blank" rel="noopener noreferrer">{org_disp}: {title_disp}</a></h3>'
            + (f'<p class="excerpt">{exc_disp}</p>' if exc_disp else "")
            + "</article>"
        )

    leads_rows = []
    for it in atlas_leads:
        for sig in it["atlas_signals"]:
            leads_rows.append(
                "<tr>"
                f"<td><code>{html.escape(it['org_id'])}</code></td>"
                f"<td><strong>{html.escape(it['org_name'])}</strong></td>"
                f"<td>{html.escape(sig['label'])}</td>"
                f"<td>{html.escape(it['published_date'] or '—')}</td>"
                f"<td><a href=\"{html.escape(it['url'], quote=True)}\" target=\"_blank\" rel=\"noopener noreferrer\">{html.escape(it['title'])}</a></td>"
                f"<td>{html.escape(sig['recommended_action'])}</td>"
                "</tr>"
            )

    body_cards = "\n".join(cards_html) if cards_html else '<p class="empty">No new announcements matched this window.</p>'
    leads_table = (
        "<table><thead><tr><th>Org ID</th><th>Company</th><th>Signal</th><th>Date</th><th>Release</th><th>Recommended Verification Action</th></tr></thead>"
        f"<tbody>{''.join(leads_rows)}</tbody></table>"
        if leads_rows
        else '<p class="empty">No Atlas maintenance leads triggered in this window.</p>'
    )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="UTF-8" />
  <meta name="viewport" content="width=device-width, initial-scale=1.0" />
  <title>PIC Marcom Company News Digest — {html.escape(run_date)}</title>
  <style>
    body {{ font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; margin: 0; background: #f6f8fa; color: #1f2328; line-height: 1.5; }}
    .wrap {{ max-width: 1020px; margin: 0 auto; padding: 20px 16px 40px; }}
    header {{ background: #ffffff; border: 1px solid #d0d7de; border-radius: 12px; padding: 20px; margin-bottom: 16px; }}
    header h1 {{ margin: 0 0 6px; font-size: 20px; }}
    .sub {{ font-size: 13px; color: #57606a; margin: 0 0 12px; }}
    .kpis {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-top: 12px; }}
    .kpi {{ background: #f6f8fa; border: 1px solid #d8dee4; border-radius: 8px; padding: 10px 12px; }}
    .kpi .k {{ font-size: 12px; color: #57606a; }}
    .kpi .v {{ font-size: 20px; font-weight: 700; font-variant-numeric: tabular-nums; }}
    .controls {{ display: flex; flex-wrap: wrap; gap: 8px; margin: 14px 0; align-items: center; }}
    .btn {{ border: 1px solid #d0d7de; background: #ffffff; color: #1f2328; padding: 6px 11px; border-radius: 999px; font-size: 12px; cursor: pointer; }}
    .btn.active {{ background: #0969da; color: #ffffff; border-color: #0969da; }}
    input.search {{ border: 1px solid #d0d7de; border-radius: 8px; padding: 6px 10px; font-size: 12px; min-width: 210px; }}
    .card {{ background: #ffffff; border: 1px solid #d0d7de; border-radius: 10px; padding: 14px 16px; margin-bottom: 10px; }}
    .card h3 {{ margin: 6px 0 4px; font-size: 15px; }}
    .card h3 a {{ color: #0969da; text-decoration: none; }}
    .card h3 a:hover {{ text-decoration: underline; }}
    .meta {{ display: flex; flex-wrap: wrap; gap: 6px; align-items: center; font-size: 12px; }}
    .badge {{ display: inline-block; padding: 2px 8px; border-radius: 999px; font-weight: 600; font-size: 12px; }}
    .tier-pic_member {{ background: #ddf4ff; color: #0550ae; }}
    .tier-watch_flagged {{ background: #fff8c5; color: #9a6700; }}
    .tier-pic_18 {{ background: #dafbe1; color: #116329; }}
    .tier-ohio {{ background: #fbefff; color: #6639ba; }}
    .tier-national {{ background: #eaeef2; color: #424a53; }}
    .badge.cat {{ background: #f6f8fa; color: #24292f; border: 1px solid #d0d7de; font-weight: 500; }}
    .date {{ color: #57606a; margin-left: auto; }}
    .excerpt {{ margin: 6px 0 0; font-size: 13px; color: #424a53; }}
    section.leads {{ margin-top: 26px; background: #ffffff; border: 1px solid #d0d7de; border-radius: 12px; padding: 16px; overflow-x: auto; }}
    table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
    th, td {{ text-align: left; padding: 8px; border-bottom: 1px solid #d8dee4; vertical-align: top; }}
    th {{ background: #f6f8fa; color: #57606a; }}
    .empty {{ font-size: 13px; color: #57606a; font-style: italic; }}
    footer {{ margin-top: 24px; font-size: 12px; color: #57606a; text-align: center; }}
  </style>
</head>
<body>
  <div class="wrap">
    <header>
      <h1>Polymer Industry Cluster — Company News &amp; Marcom Digest</h1>
      <p class="sub">Window: {html.escape(since_date)} to {html.escape(run_date)} · Generated from canonical Polymer Industry Atlas own-domain newsrooms &amp; public SEC EDGAR filings (read-only).</p>
      <div class="kpis">
        <div class="kpi"><div class="k">Marcom Announcements</div><div class="v">{len(marcom_items)}</div></div>
        <div class="kpi"><div class="k">PIC Member Releases</div><div class="v">{sum(1 for x in marcom_items if x['priority_tier'] == 'PIC_MEMBER')}</div></div>
        <div class="kpi"><div class="k">PIC-18 Releases</div><div class="v">{sum(1 for x in marcom_items if x['priority_tier'] == 'PIC_18')}</div></div>
        <div class="kpi"><div class="k">Atlas Maintenance Leads</div><div class="v">{len(leads_rows)}</div></div>
        <div class="kpi"><div class="k">Sources Polled</div><div class="v">{summary['feeds_polled'] + summary['html_newsrooms_polled'] + summary['sec_filings_polled']}</div></div>
      </div>
    </header>

    <div class="controls">
      <button class="btn active" data-tier="ALL">All Tiers</button>
      <button class="btn" data-tier="PIC_MEMBER">PIC Members</button>
      <button class="btn" data-tier="PIC_18">PIC-18</button>
      <button class="btn" data-tier="OHIO">Rest of Ohio</button>
      <button class="btn" data-tier="NATIONAL">National</button>
      <input class="search" id="q" type="text" placeholder="Filter company, keyword, or category..." />
    </div>

    <main id="cards">{body_cards}</main>

    <section class="leads">
      <h2 style="margin-top:0;font-size:16px;">Lane B — Atlas Maintenance Leads (Read-Only Verification Queue)</h2>
      <p class="sub">Per AGENTS.md §3, signal hits never auto-change Atlas status or fields; each lead queues human/verifier review.</p>
      {leads_table}
    </section>

    <footer>Polymer Industry Atlas · scripts/watch_signals.py · Zero paid/licensed sources · Read-only against data/</footer>
  </div>
  <script>
    let activeTier = "ALL";
    function filterCards() {{
      const q = (document.getElementById("q").value || "").toLowerCase();
      document.querySelectorAll(".card").forEach((c) => {{
        const tOk = activeTier === "ALL" || c.dataset.tier === activeTier;
        const qOk = !q || c.textContent.toLowerCase().includes(q);
        c.style.display = (tOk && qOk) ? "" : "none";
      }});
    }}
    document.querySelectorAll(".btn").forEach((b) => {{
      b.addEventListener("click", () => {{
        document.querySelectorAll(".btn").forEach((x) => x.classList.remove("active"));
        b.classList.add("active");
        activeTier = b.dataset.tier;
        filterCards();
      }});
    }});
    document.getElementById("q").addEventListener("input", filterCards);
  </script>
</body>
</html>
"""


def render_marcom_rss(items: list[dict], run_date: str) -> str:
    marcom_items = [it for it in items if it["include_marcom"]]
    now_rfc = email.utils.format_datetime(dt.datetime.now(dt.timezone.utc))
    parts = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0">',
        "  <channel>",
        "    <title>Polymer Industry Cluster — Company News Digest</title>",
        "    <link>https://polymerindustrycluster.github.io/polymer-atlas/</link>",
        f"    <description>Curated polymer cluster announcements generated {xml_escape(run_date)} from canonical own-domain newsrooms and public filings.</description>",
        f"    <lastBuildDate>{xml_escape(now_rfc)}</lastBuildDate>",
    ]
    for it in marcom_items[:150]:
        pub = ""
        if it["published_date"]:
            try:
                d = dt.datetime.fromisoformat(it["published_date"]).replace(tzinfo=dt.timezone.utc)
                pub = email.utils.format_datetime(d)
            except ValueError:
                pub = ""
        parts.extend([
            "    <item>",
            f"      <title>{xml_escape(it['org_name'] + ': ' + it['title'])}</title>",
            f"      <link>{xml_escape(it['url'])}</link>",
            f"      <guid isPermaLink=\"false\">{xml_escape(it['item_key'])}</guid>",
            f"      <category>{xml_escape(it['marcom_category_label'])}</category>",
            f"      <category>{xml_escape(PRIORITY_LABELS[it['priority_tier']])}</category>",
            *([] if not pub else [f"      <pubDate>{xml_escape(pub)}</pubDate>"]),
            f"      <description>{xml_escape(it['excerpt'] or it['title'])}</description>",
            "    </item>",
        ])
    parts.extend(["  </channel>", "</rss>"])
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# Subcommand: run (poll feeds + HTML newsrooms + SEC EDGAR + WARN CSV)
# ---------------------------------------------------------------------------

def cmd_run(args: argparse.Namespace) -> int:
    rules = compile_rules(load_rules(args.rules))
    if rules["errors"]:
        for e in rules["errors"]:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    orgs = load_atlas_universe(
        repo_root=args.repo_root,
        extra_sources_csv=args.extra_sources,
        include_sec_parents=args.include_sec_parents,
    )
    cohort_orgs = filter_cohort(orgs, args.cohort, args.org_ids)

    today = dt.date.today()
    run_date = today.isoformat()
    since_date = args.since or (today - dt.timedelta(days=args.days)).isoformat()

    seen_keys: set[str] = set()
    if args.state_file and os.path.exists(args.state_file):
        with open(args.state_file, encoding="utf-8") as f:
            seen_keys = set(json.load(f).get("seen_keys", []))

    fetcher = PoliteFetcher(rules["blocked_hosts"], timeout=args.timeout)
    health_rows: list[dict] = []
    raw_items: list[tuple[dict, dict]] = []  # (org, raw_item)

    # Select polling jobs respecting --max-feeds
    feed_orgs = [o for o in cohort_orgs if o["newsroom_feed_url"]]
    html_orgs = [
        o for o in cohort_orgs
        if args.include_html_newsrooms and o["newsroom_url"] and not o["newsroom_feed_url"]
    ]
    sec_orgs = [o for o in cohort_orgs if args.include_sec and o["sec_ciks"]]

    if args.max_feeds > 0:
        feed_orgs = feed_orgs[: args.max_feeds]
        html_orgs = html_orgs[: args.max_feeds]
        sec_orgs = sec_orgs[: args.max_feeds]

    def _poll_feed(o: dict) -> tuple[dict, list[dict]]:
        furl = o["newsroom_feed_url"]
        resp = fetcher.fetch(furl)
        hrow = {
            "org_id": o["org_id"],
            "org_name": o["display_name"],
            "priority_tier": o["priority_tier"],
            "source_type": "rss_feed",
            "url": furl,
            "http_status": resp["status"],
            "feed_type": "",
            "items_total": 0,
            "items_in_window": 0,
            "latest_item_date": "",
            "a11_047_domain_check": "",
            "discovered_feed_url": "",
            "error": resp["error"],
        }
        if not resp["ok"]:
            return hrow, []
        ftype, items, perr = parse_feed_xml(resp["body"], resp["final_url"])
        hrow["feed_type"] = ftype
        hrow["items_total"] = len(items)
        hrow["error"] = perr
        hrow["a11_047_domain_check"] = check_a11_047_domain_overlap(items, o["website"], o["newsroom_url"])
        if ftype == "html_not_feed":
            hp = parse_html_newsroom(resp["body"], resp["final_url"])
            if hp["alternate_feeds"]:
                hrow["discovered_feed_url"] = hp["alternate_feeds"][0]["url"]
        dates = sorted([it["published_date"] for it in items if it.get("published_date")], reverse=True)
        if dates:
            hrow["latest_item_date"] = dates[0]
        kept = []
        for it in items:
            if it["published_date"] and it["published_date"] < since_date:
                continue
            it["source_type"] = "rss_feed"
            kept.append(it)
        hrow["items_in_window"] = len(kept)
        return hrow, kept

    def _poll_html(o: dict) -> tuple[dict, list[dict]]:
        nurl = o["newsroom_url"]
        resp = fetcher.fetch(nurl)
        hrow = {
            "org_id": o["org_id"],
            "org_name": o["display_name"],
            "priority_tier": o["priority_tier"],
            "source_type": "html_newsroom",
            "url": nurl,
            "http_status": resp["status"],
            "feed_type": "html",
            "items_total": 0,
            "items_in_window": 0,
            "latest_item_date": "",
            "a11_047_domain_check": "",
            "discovered_feed_url": "",
            "error": resp["error"],
        }
        if not resp["ok"]:
            return hrow, []
        hp = parse_html_newsroom(resp["body"], resp["final_url"])
        if hp["alternate_feeds"]:
            hrow["discovered_feed_url"] = hp["alternate_feeds"][0]["url"]
        items = hp["items"]
        hrow["items_total"] = len(items)
        dates = sorted([it["published_date"] for it in items if it.get("published_date")], reverse=True)
        if dates:
            hrow["latest_item_date"] = dates[0]
        kept = []
        for it in items:
            if it["published_date"] and it["published_date"] < since_date:
                continue
            it["source_type"] = "html_newsroom"
            kept.append(it)
        hrow["items_in_window"] = len(kept)
        return hrow, kept

    def _poll_sec(o: dict) -> tuple[dict, list[dict]]:
        cik_info = o["sec_ciks"][0]
        cik_clean = re.sub(r"\D", "", cik_info["cik"]).zfill(10)
        surl = f"https://data.sec.gov/submissions/CIK{cik_clean}.json"
        resp = fetcher.fetch(surl, accept="application/json")
        hrow = {
            "org_id": o["org_id"],
            "org_name": o["display_name"],
            "priority_tier": o["priority_tier"],
            "source_type": "sec_edgar",
            "url": surl,
            "http_status": resp["status"],
            "feed_type": "sec_json",
            "items_total": 0,
            "items_in_window": 0,
            "latest_item_date": "",
            "a11_047_domain_check": "sec_gov",
            "discovered_feed_url": "",
            "error": resp["error"],
        }
        if not resp["ok"]:
            return hrow, []
        try:
            items = parse_sec_submissions_json(
                resp["body"], cik_clean, rules["sec_form_types"], since_date, rules["sec_8k_item_map"]
            )
        except Exception as exc:
            hrow["error"] = f"sec_parse_error:{exc}"
            return hrow, []
        hrow["items_total"] = len(items)
        hrow["items_in_window"] = len(items)
        if items:
            hrow["latest_item_date"] = items[0]["published_date"]
        for it in items:
            it["source_type"] = "sec_edgar"
        return hrow, items

    if not args.offline:
        with concurrent.futures.ThreadPoolExecutor(max_workers=args.workers) as pool:
            futs = []
            for o in feed_orgs:
                futs.append((o, pool.submit(_poll_feed, o)))
            for o in html_orgs:
                futs.append((o, pool.submit(_poll_html, o)))
            for o in sec_orgs:
                futs.append((o, pool.submit(_poll_sec, o)))
            for o, fut in futs:
                hrow, items = fut.result()
                health_rows.append(hrow)
                for it in items:
                    raw_items.append((o, it))

    # Optional WARN CSV matching (always works offline too!)
    warn_matches = parse_warn_csv(args.warn_csv, orgs, since_date=since_date) if args.warn_csv else []
    for wm in warn_matches:
        raw_items.append((wm["org"], wm))

    # Classify, deduplicate, and filter against seen state
    classified: list[dict] = []
    batch_seen: set[str] = set()
    for o, raw_it in raw_items:
        c = classify_item(raw_it, rules, o)
        if c is None:
            continue
        if c["item_key"] in batch_seen or c["item_key"] in seen_keys:
            continue
        batch_seen.add(c["item_key"])
        classified.append(c)

    # Sort: Priority tier ascending, then published_date descending (undated last), then company name
    classified.sort(
        key=lambda c: (
            c["priority_rank"],
            0 if c["published_date"] else 1,
            "" if not c["published_date"] else _invert_date(c["published_date"]),
            c["org_name"].lower(),
        )
    )

    os.makedirs(args.out_dir, exist_ok=True)
    summary = {
        "run_date": run_date,
        "since_date": since_date,
        "cohort": args.cohort,
        "feeds_polled": 0 if args.offline else len(feed_orgs),
        "html_newsrooms_polled": 0 if args.offline else len(html_orgs),
        "sec_filings_polled": 0 if args.offline else len(sec_orgs),
        "warn_matches": len(warn_matches),
        "total_new_items": len(classified),
        "marcom_items": sum(1 for c in classified if c["include_marcom"]),
        "atlas_leads": sum(len(c["atlas_signals"]) for c in classified),
        "healthy_sources": sum(1 for h in health_rows if not h["error"]),
        "failed_sources": sum(1 for h in health_rows if h["error"]),
        "a11_047_domain_mismatches": sum(
            1 for h in health_rows if h["a11_047_domain_check"].startswith("domain_mismatch")
        ),
    }

    # 1. marcom_digest.md
    with open(os.path.join(args.out_dir, "marcom_digest.md"), "w", encoding="utf-8") as f:
        f.write(render_marcom_markdown(classified, summary, run_date, since_date))

    # 2. marcom_digest.html
    with open(os.path.join(args.out_dir, "marcom_digest.html"), "w", encoding="utf-8") as f:
        f.write(render_marcom_html(classified, summary, run_date, since_date))

    # 3. marcom_feed.xml
    with open(os.path.join(args.out_dir, "marcom_feed.xml"), "w", encoding="utf-8") as f:
        f.write(render_marcom_rss(classified, run_date))

    # 4. atlas_leads.csv
    lead_fields = [
        "lead_id", "org_id", "org_name", "priority_tier", "signal_type", "signal_label",
        "source_type", "published_date", "title", "url", "excerpt",
        "recommended_action", "current_status", "monitor_watch",
    ]
    lead_rows = []
    for idx, c in enumerate(classified, 1):
        for sidx, sig in enumerate(c["atlas_signals"], 1):
            lead_rows.append({
                "lead_id": f"SIG-{run_date.replace('-', '')}-{idx:04d}-{sidx}",
                "org_id": c["org_id"],
                "org_name": c["org_name"],
                "priority_tier": c["priority_tier"],
                "signal_type": sig["id"],
                "signal_label": sig["label"],
                "source_type": c["source_type"],
                "published_date": c["published_date"],
                "title": c["title"],
                "url": c["url"],
                "excerpt": c["excerpt"],
                "recommended_action": sig["recommended_action"],
                "current_status": c["current_status"],
                "monitor_watch": "true" if c["monitor_watch"] else "false",
            })
    with open(os.path.join(args.out_dir, "atlas_leads.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=lead_fields)
        w.writeheader()
        w.writerows(lead_rows)

    # 5. feed_health.csv
    health_fields = [
        "org_id", "org_name", "priority_tier", "source_type", "url",
        "http_status", "feed_type", "items_total", "items_in_window",
        "latest_item_date", "a11_047_domain_check", "discovered_feed_url", "error",
    ]
    health_rows.sort(key=lambda h: (PRIORITY_ORDER.get(h["priority_tier"], 9), h["org_name"].lower()))
    with open(os.path.join(args.out_dir, "feed_health.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=health_fields)
        w.writeheader()
        w.writerows(health_rows)

    # 6. run_summary.json (+ classified_items.json for downstream dashboards)
    with open(os.path.join(args.out_dir, "run_summary.json"), "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    with open(os.path.join(args.out_dir, "classified_items.json"), "w", encoding="utf-8") as f:
        json.dump(classified, f, indent=2)

    # Optional incremental state save
    if args.state_file:
        os.makedirs(os.path.dirname(os.path.abspath(args.state_file)), exist_ok=True)
        merged_keys = sorted(seen_keys | batch_seen)
        with open(args.state_file, "w", encoding="utf-8") as f:
            json.dump({"updated_at": run_date, "seen_keys": merged_keys}, f, indent=2)

    print(
        f"Run complete ({since_date}..{run_date}) -> {args.out_dir}\n"
        f"  Polled: {summary['feeds_polled']} RSS/Atom, {summary['html_newsrooms_polled']} HTML newsrooms, "
        f"{summary['sec_filings_polled']} SEC CIKs ({summary['healthy_sources']} ok / {summary['failed_sources']} err)\n"
        f"  Output: {summary['marcom_items']} Marcom items, {summary['atlas_leads']} Atlas maintenance leads, "
        f"{summary['a11_047_domain_mismatches']} A11-047 domain mismatches"
    )
    return 0


def _invert_date(iso_date: str) -> str:
    return "".join(str(9 - int(ch)) if ch.isdigit() else ch for ch in iso_date)


# ---------------------------------------------------------------------------
# CLI entrypoint
# ---------------------------------------------------------------------------

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        description="Polymer Industry Atlas — Two-Lane Company News & Signals Monitor + Marcom Digest"
    )
    p.add_argument("--repo-root", default=REPO_ROOT, help="Path to polymer-atlas repo root")
    p.add_argument("--rules", default=DEFAULT_RULES_PATH, help="Path to signal_rules.json")
    sub = p.add_subparsers(dest="cmd", required=True)

    p_cov = sub.add_parser("coverage", help="Zero-network audit of newsroom/feed/SEC readiness")
    p_cov.add_argument("--extra-sources", default=None, help="Optional CSV overlay of candidate newsrooms/feeds")
    p_cov.add_argument("--include-sec-parents", action="store_true")
    p_cov.add_argument("--json", action="store_true")
    p_cov.set_defaults(func=cmd_coverage)

    p_val = sub.add_parser("validate-rules", help="Validate signal_rules.json regexes and blocked_hosts guardrails")
    p_val.set_defaults(func=cmd_validate_rules)

    p_run = sub.add_parser("run", help="Poll feeds/newsrooms/SEC/WARN and generate Marcom Digest + Atlas Leads")
    p_run.add_argument("--cohort", choices=["pic-members", "watch", "pic-18", "ohio", "all"], default="pic-18")
    p_run.add_argument("--org-ids", nargs="*", default=None, help="Explicit org_id list overriding --cohort")
    p_run.add_argument("--days", type=int, default=30, help="Lookback window in days (ignored if --since is set)")
    p_run.add_argument("--since", default=None, help="Explicit YYYY-MM-DD start date")
    p_run.add_argument("--out-dir", required=True, help="Output directory for digest, RSS, leads, and health CSVs")
    p_run.add_argument("--extra-sources", default=None, help="Optional staged CSV overlay (e.g., discovered newsrooms)")
    p_run.add_argument("--warn-csv", default=None, help="Optional state WARN notice CSV file to match")
    p_run.add_argument("--state-file", default=None, help="Optional seen_urls.json for incremental weekly runs")
    p_run.add_argument("--include-html-newsrooms", action="store_true", help="Also parse own-domain HTML newsroom pages without RSS feeds")
    p_run.add_argument("--include-sec", action="store_true", help="Also poll public SEC EDGAR submissions JSON for SEC_CIK orgs")
    p_run.add_argument("--include-sec-parents", action="store_true", help="Include SEC_CIK_PARENT_FILER entries as well")
    p_run.add_argument("--max-feeds", type=int, default=0, help="Optional cap per source class (0 = no cap)")
    p_run.add_argument("--workers", type=int, default=8, help="Concurrent HTTP workers (default 8)")
    p_run.add_argument("--timeout", type=float, default=12.0, help="Per-request HTTP timeout in seconds")
    p_run.add_argument("--offline", action="store_true", help="Skip HTTP fetches (e.g. WARN-only local matching)")
    p_run.set_defaults(func=cmd_run)

    p_disc = sub.add_parser("discover", help="Politely discover missing own-domain newsroom_url / newsroom_feed_url")
    p_disc.add_argument("--cohort", choices=["pic-members", "watch", "pic-18", "ohio", "all"], default="pic-members")
    p_disc.add_argument("--org-ids", nargs="*", default=None)
    p_disc.add_argument("--missing-only", action="store_true", default=True)
    p_disc.add_argument("--all-in-cohort", dest="missing_only", action="store_false")
    p_disc.add_argument("--limit", type=int, default=0)
    p_disc.add_argument("--max-fetches", type=int, default=6, help="Max HTTP fetches per org (AGENTS.md §2.8 default 6)")
    p_disc.add_argument("--workers", type=int, default=6)
    p_disc.add_argument("--timeout", type=float, default=12.0)
    p_disc.add_argument("--out", required=True, help="Output review-packet CSV path")
    p_disc.set_defaults(func=cmd_discover)

    return p


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
