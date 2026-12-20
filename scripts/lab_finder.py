#!/usr/bin/env python3
"""Lab Finder tables (SCHEMA §4.25): field sets and one fail-closed checker.

validate.py (V-71) and the task replay both call `check`, so the rule set lives once.
A table that is missing, has the wrong header or holds a row that does not resolve is an error;
nothing here infers a finding, a host or a status from another table.
"""
import re
from datetime import date, datetime
from urllib.parse import unquote, urlsplit

FIELDS = {
    "test_methods": ["method_id", "standard_code", "name", "family", "aliases", "source_ref", "observed_date",
                     "created_by"],
    "lab_test_offerings": ["offering_id", "method_id", "host_org_id", "site_id", "program_id", "equipment_id",
                           "material", "restrictions", "access_mode", "source_ref", "observed_date",
                           "withdrawn_date", "created_by", "request_url"],
    "lab_accreditations": ["accreditation_id", "site_id", "accreditor", "certificate_number", "standard",
                           "scope_date", "valid_to", "source_ref", "observed_date", "withdrawn_date", "created_by",
                           "commercial_code", "commercial_source", "commercial_observed_date"],
    "accreditation_scope_methods": ["scope_method_id", "accreditation_id", "method_id", "material", "restrictions",
                                    "page", "created_by"],
}
KEY = {"test_methods": ("method_id", "TST"), "lab_test_offerings": ("offering_id", "LTO"),
       "lab_accreditations": ("accreditation_id", "LAC"), "accreditation_scope_methods": ("scope_method_id", "LSM")}
ACCESS_MODES = {"fee_for_service", "collaboration", "member_access", "internal_only", "not_stated"}  # §4.19
PHONE = re.compile(r"\d{3}[-.) ]+\d{3}[-. ]\d{4}")
SPREADSHEET_DAMAGE = re.compile(r"\d+\.0+|\d(?:\.\d+)?[eE][+-]?\d+")  # "00123" saved as 123.0 or 1.2E+05
PAGE = re.compile(r"([1-9]\d*)(?:-([1-9]\d*))?")


def _date(s):
    try:
        return datetime.strptime(s, "%Y-%m-%d").date() if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s or "") else None
    except ValueError:
        return None


def norm(s):
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def url_problem(u):
    """Why a source_ref is not an ordinary public link, or ''."""
    try:
        p = urlsplit(u or "")  # urlparse would cut ";params" off the path and hide them from the contact scan
        port, host = p.port, p.hostname
    except ValueError:
        return "is a malformed link"
    if p.scheme not in ("http", "https") or not host or re.search(r"\s", u) or port == 0:
        return "not an http(s) link"
    if p.username or p.password or "@" in p.netloc:
        return "carries credentials"
    if re.search(r"(?:^|/)staging(?:/|$)", p.path):
        return "is a staging pointer"
    text = p.path + "?" + p.query + "#" + p.fragment
    for _ in range(3):  # plain, percent-escaped and double-escaped contact strings
        if "@" in text or PHONE.search(text):
            return "carries contact data in its path or query"
        text = unquote(text)
    return ""


def own_page(url, website):
    """Is url on the host's own website? The evidence gate's own-domain test: registrable domain (three labels under a
    country second-level such as .co.uk), and on a shared platform the same host under the website's path."""
    try:
        import check_evidence_binding as b
    except ImportError:
        from . import check_evidence_binding as b
    src = b.host_path(url, preserve_path=True)
    sites = [b.host_path(w, preserve_path=True) for w in re.split(r"[;,\s]+", website or "") if w]
    return any(re.fullmatch(r"[a-z0-9-]+(\.[a-z0-9-]+)*\.[a-z]{2,}", h) and b.own_domain(src, (h, pth)) for h, pth in sites)


def request_problem(url, website):
    """Accept a generic public form path. Keep recipient and tracking parameters out of Atlas."""
    if not url:
        return ""
    why = url_problem(url)
    if why:
        return why
    if not re.fullmatch(r"https://[a-zA-Z0-9.-]+/[a-zA-Z0-9_/-]+", url):
        return "must be a public HTTPS path"
    if not own_page(url, website):
        return "is not on the host's own domain"
    return ""


def check(tables, orgs, sites, programs, equipment, today=None):
    """tables: {name: (header, rows)}; orgs: {org_id: website}; sites: {site_id: org_id};
    programs: {program_id: institution_org_id}; equipment: [row dicts]. Returns error strings."""
    today = today or date.today()
    errs = []
    for name, want in FIELDS.items():
        if name not in tables:
            errs.append(f"{name}.csv: file missing (SCHEMA §4.25, V-71)")
        elif tables[name][0] != want:
            errs.append(f"{name}.csv: header does not match the §4.25 field set (V-71)")
    if errs:
        return errs
    shaped = []
    for n in FIELDS:  # a short or long CSV row is an error and leaves the table, so no later rule reads a None
        good = []
        for i, r in enumerate(tables[n][1], 2):
            if None in r or any(v is None for v in r.values()):
                errs.append(f"{n}.csv:{i} {r.get(FIELDS[n][0])} row length differs from the header (V-71)")
            else:
                good.append(r)
        shaped.append(good)
    methods, offers, accs, scopes = shaped
    eqp = {r["equipment_id"]: r for r in equipment}

    def err(name, i, rid, msg):
        errs.append(f"{name}.csv:{i} {rid} {msg} (V-71)")

    def common(name, i, r, rid):
        for c, v in r.items():
            if v != v.strip() or "\n" in v or "\r" in v:
                err(name, i, rid, f"{c} has stray whitespace or a line break")
            elif c not in ("source_ref", "commercial_source") and ("@" in v or PHONE.search(v)):
                err(name, i, rid, f"{c} looks like contact data")
        key, pre = KEY[name]
        if not re.fullmatch(pre + r"-\d{6}", rid or ""):
            err(name, i, rid, f"{key} does not match {pre}-######")
        if not (r.get("created_by") or "").strip():
            err(name, i, rid, "created_by empty")
        for c in ("observed_date", "withdrawn_date", "scope_date", "valid_to"):
            if r.get(c) and not _date(r[c]):
                err(name, i, rid, f"{c} is not a full ISO date")
        if r.get("observed_date") and _date(r["observed_date"]) and _date(r["observed_date"]) > today:
            err(name, i, rid, "observed_date is in the future")
        if r.get("withdrawn_date") and _date(r["withdrawn_date"]) and _date(r.get("observed_date")) \
                and _date(r["withdrawn_date"]) < _date(r["observed_date"]):
            err(name, i, rid, "withdrawn_date precedes observed_date")
        for c in ("name", "family", "material", "restrictions", "standard_code", "accreditor", "standard", "certificate_number"):
            if ";" in (r.get(c) or ""):
                err(name, i, rid, f"{c} holds ';' (plain text; only aliases are ';'-separated)")
        if "source_ref" in r and (why := url_problem(r["source_ref"])):
            err(name, i, rid, f"source_ref {why}")

    ids = {n: set() for n in FIELDS}
    mids, live = set(), {}
    for i, r in enumerate(methods, 2):
        mid = r["method_id"]
        common("test_methods", i, r, mid)
        if mid in ids["test_methods"]:
            err("test_methods", i, mid, "duplicate method_id")
        ids["test_methods"].add(mid)
        code = r["standard_code"]
        if code and (not re.search(r"\d", code) or not code[0].isalpha() or "  " in code):
            err("test_methods", i, mid, "standard_code must start with a letter, hold a digit and use single spaces")
        for c in ("name", "family", "observed_date"):
            if not r[c]:
                err("test_methods", i, mid, f"{c} empty")
        # Suffixes and parts stay distinct rows: the key is the exact (code, name), never a stem.
        k = (norm(code), norm(r["name"]))
        if k in live:
            err("test_methods", i, mid, f"duplicates {live[k]} (same standard_code and name)")
        live[k] = mid
        mids.add(mid)

    elive = {}
    for i, r in enumerate(offers, 2):
        oid = r["offering_id"]
        common("lab_test_offerings", i, r, oid)
        if oid in ids["lab_test_offerings"]:
            err("lab_test_offerings", i, oid, "duplicate offering_id")
        ids["lab_test_offerings"].add(oid)
        host, site, prog, eq = r["host_org_id"], r["site_id"], r["program_id"], r["equipment_id"]
        if r["method_id"] not in mids:
            err("lab_test_offerings", i, oid, "method_id does not resolve")
        if host not in orgs:
            err("lab_test_offerings", i, oid, "host_org_id does not resolve")
        if site and sites.get(site) != host:
            err("lab_test_offerings", i, oid, "site_id does not resolve to a site of host_org_id")
        if prog and programs.get(prog) != host:
            err("lab_test_offerings", i, oid, "program_id does not resolve to a program of host_org_id")
        if eq:
            e = eqp.get(eq)
            if e is None:
                err("lab_test_offerings", i, oid, "equipment_id does not resolve")
            else:
                if e["host_org_id"] != host:
                    err("lab_test_offerings", i, oid, "equipment belongs to another host")
                if e["site_id"] and e["site_id"] != site:
                    err("lab_test_offerings", i, oid, "equipment is pinned to another site")
                if e["program_id"] and e["program_id"] != prog:
                    err("lab_test_offerings", i, oid, "equipment is pinned to another program")
        if r["access_mode"] not in ACCESS_MODES or r["access_mode"] == "internal_only":
            err("lab_test_offerings", i, oid, "access_mode must be a §4.19 value other than internal_only")
        if not r["observed_date"]:
            err("lab_test_offerings", i, oid, "observed_date empty")
        # Own-source offer: the page sits on the host's own domain. No site, no offer.
        if why := request_problem(r.get("request_url"), orgs.get(host)):
            err("lab_test_offerings", i, oid, f"request_url {why}")
        if not url_problem(r["source_ref"]) and host in orgs and not own_page(r["source_ref"], orgs[host]):
            err("lab_test_offerings", i, oid, "source_ref is not on the host's own domain")
        k = (r["method_id"], host, site, prog, eq, norm(r["material"]), norm(r["restrictions"]))
        if not r["withdrawn_date"]:
            if k in elive:
                err("lab_test_offerings", i, oid, f"duplicates live row {elive[k]}")
            elive[k] = oid

    alive = {}
    for i, r in enumerate(accs, 2):
        aid = r["accreditation_id"]
        common("lab_accreditations", i, r, aid)
        if aid in ids["lab_accreditations"]:
            err("lab_accreditations", i, aid, "duplicate accreditation_id")
        ids["lab_accreditations"].add(aid)
        if r["site_id"] not in sites:
            err("lab_accreditations", i, aid, "site_id does not resolve (the certificate names one exact site)")
        for c in ("accreditor", "certificate_number", "standard", "scope_date", "observed_date"):
            if not r[c]:
                err("lab_accreditations", i, aid, f"{c} empty")
        code, source, observed = (r.get(k) for k in ("commercial_code", "commercial_source", "commercial_observed_date"))
        if code or source or observed:
            if (r["accreditor"] != "A2LA" or code not in ("C1", "C2", "C3")
                    or not re.fullmatch(r"https://customer[.]a2la[.]org/index[.]cfm[?]event=directory[.]detail&labPID="
                                        r"[0-9A-F]{8}(?:-[0-9A-F]{4}){3}-[0-9A-F]{12}", source or "")
                    or not _date(observed or "") or _date(observed) > today):
                err("lab_accreditations", i, aid, "commercial code needs an A2LA directory source and observation date")
        if SPREADSHEET_DAMAGE.fullmatch(r["certificate_number"]):
            err("lab_accreditations", i, aid, "certificate_number looks spreadsheet-damaged (lost zeros or exponent)")
        s, v, o = _date(r["scope_date"]), _date(r["valid_to"]), _date(r["observed_date"])
        if s and o and s > o:
            err("lab_accreditations", i, aid, "scope_date is after observed_date")
        if v and s and v < s:
            err("lab_accreditations", i, aid, "valid_to precedes scope_date")
        # A scope past its own end date is history. It enters only withdrawn; the date never sets a status.
        if v and o and v < o and not r["withdrawn_date"]:
            err("lab_accreditations", i, aid, "valid_to precedes observed_date and the row is not withdrawn")
        k = (r["site_id"], norm(r["accreditor"]), r["certificate_number"], r["scope_date"])
        if k in alive:
            err("lab_accreditations", i, aid, f"duplicates {alive[k]} (same site, accreditor, certificate, scope date)")
        alive[k] = aid

    seen, covered = {}, set()
    for i, r in enumerate(scopes, 2):
        sid = r["scope_method_id"]
        common("accreditation_scope_methods", i, r, sid)
        if sid in ids["accreditation_scope_methods"]:
            err("accreditation_scope_methods", i, sid, "duplicate scope_method_id")
        ids["accreditation_scope_methods"].add(sid)
        if r["accreditation_id"] not in ids["lab_accreditations"]:
            err("accreditation_scope_methods", i, sid, "accreditation_id does not resolve")
        if r["method_id"] not in mids:
            err("accreditation_scope_methods", i, sid, "method_id does not resolve")
        pg = PAGE.fullmatch(r["page"])
        if not pg or pg[2] and int(pg[2]) < int(pg[1]):
            err("accreditation_scope_methods", i, sid, "page must be a page number or an ascending range, without a leading zero")
        covered.add(r["accreditation_id"])
        k = (r["accreditation_id"], r["method_id"], norm(r["material"]), norm(r["restrictions"]))
        if k in seen:
            err("accreditation_scope_methods", i, sid, f"duplicates {seen[k]}")
        seen[k] = sid
    for aid in sorted(ids["lab_accreditations"] - covered):
        errs.append(f"lab_accreditations.csv {aid} has no accreditation_scope_methods row (V-71)")
    return errs
