"""Replay the eight plant disclosures and the exact capability and consumer deltas."""
from datetime import datetime
from pathlib import Path
import re
import runpy
import shutil
from tempfile import TemporaryDirectory
from time import sleep
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
BASE = "a81f67cff39f06d04f0a96458660ee6824228983"
SCREEN = "3dc405711b7e41acd178f382180931398faab641"
SEAL = "a08f3d2adac2ddc4dce921b5c6a41a80e41b502ccd4962aed3b8ac150dc046d6"
TERM = "injection_molding"
prior = runpy.run_path(str(HERE.parent / "pic18-bound-capabilities-2026-12-11/check.py"))
ROOT, CAPS, DAY, git, parse, require, sha, unique, csv_bytes, gate, reject, rollup = (
    prior[k] for k in "ROOT CAPS DAY git parse require sha unique csv_bytes gate reject rollup".split())
helpers = prior["air"]["prior"]
compare = prior["air"]["compare"]
import match_program_capabilities as pm
import site_corpus
import value_basis
from atlas import reserved_ids
from matching import same_street
from regions import PIC18


def scope(packet, old):
    def tagged(ref):
        return {s["site_id"] for s in parse(git("show", f"{ref}:data/sites_OH.csv"))
                if s["state"] == "OH" and s["county"] in PIC18 and s["operating_status"] == "active"
                and s["verification_tier"] in pm.TIERS and TERM in pm.tokens(s["processes"])}

    def existing(rows):
        return {r["site_id"] for r in rows if r["capability_type"] == "process"
                and r["term"] == TERM and not r["withdrawn_date"]}

    signals = {f"SITE-{n:06d}" for n in (39, 72, 105, 117, 119, 361, 418, 420, 631, 655, 971, 1390, 1487, 1770)}
    earlier, current = tagged(SCREEN), tagged(BASE)
    extra = {"SITE-000245", "SITE-000661"}
    require(len(earlier) == 62 and signals <= earlier and current == earlier | extra and extra <= existing(old),
            "screen or later site coverage changed")
    ids = [r["site_id"] for r in packet]
    require(len(ids) == 9 and ids == sorted(signals - existing(parse(git("show", f"{SCREEN}:{CAPS}"))))
            == sorted(signals - existing(old)), "missing, repeated or substituted site")
    hold, = [r for r in packet if r["decision"] != "admit"]
    require(hold["site_id"] == "SITE-000655" and hold["decision"] == "hold" and not hold["capability_id"]
            and hold["url"].endswith(".pdf"), "certificate alone cannot support a capability")


def page_text(sid, role, quotes, text, body):
    col = "archive_offset" if role == "archive" else "offset"
    require(quotes and body, f"{sid}: missing text")
    for q in quotes:
        phrase, pos = q["quote"], int(q[col])
        require(phrase and text[pos:pos + len(phrase)] == phrase, f"{sid}: shifted or missing passage")
        require(q["region"] == "context" or phrase in body, f"{sid}: missing body text")
    if sid == "SITE-000361":
        # The same words occur in navigation. Only the equipment entry below Valplast qualifies.
        start = int(quotes[0][col])
        block = text[start:]
        equipment = re.search(r"square feet \d+ (Injection Molding) [\d-]+ ton", block)
        require(equipment and start + equipment.start(1) == int(quotes[1][col])
                and "Wadsworth" not in block[:equipment.end()] and equipment.group() in body,
                "wrong plant or navigation label")


def archive(url, live):
    m = re.fullmatch(r"https://web\.archive\.org/web/(\d{14})id_/(https://.+)", url)
    require(m and "20241212" <= m[1][:8] <= "20261211" and m[2] == live, "outside capture window or wrong page")


def replay(admit, owners):
    pages = pm.read_rows(HERE / "CAPTURES.csv")
    spans = pm.read_rows(HERE / "quotes.csv")
    index = unique(pages, lambda p: (p["site_id"], p["role"]), "page")
    places = {"SITE-000039", "SITE-000418", "SITE-000971", "SITE-001390"}
    require(set(index) == {(sid, role) for sid in admit for role in ("live", "archive")}
            | {(sid, "place") for sid in places}, "missing or extra page")
    for (sid, role), p in index.items():
        url, row = p["url"], admit[sid]
        stamp = datetime.fromisoformat(p["read_utc"])
        require(p["read_utc"].endswith("+00:00") and stamp.astimezone(ZoneInfo("America/New_York")).date().isoformat() == DAY,
                "wrong observation date")
        if role == "archive":
            archive(url, row["url"])
        else:
            require((role == "place" or url == row["url"]) and url.startswith("https://")
                    and gate.website_domain_matches(url, owners[row["org_id"]]["website"]), "wrong operator page")
        require(not site_corpus.linkedin_url(url) and not site_corpus.STAFF_PATH.search(urlsplit(url).path), "excluded URL")
        raw = gate.fetch_url(url)
        html = raw.decode()
        require(not site_corpus.challenged(200, html) and not site_corpus.private_page(url, html), "excluded response")
        text = gate.capture_text(raw)
        require(sha(text.encode()) == p["main_sha256"] and (role != "archive" or sha(raw) == p["sha256"]),
                f"{sid} {role}: changed text or archive bytes")
        parser = prior["web"]["Body"]()
        parser.feed(html)
        parser.close()
        body = gate.norm_space(" ".join(parser.main or parser.parts))
        quotes = [q for q in spans if q["site_id"] == sid and q["page"] == ("place" if role == "place" else "process")]
        page_text(sid, role, quotes, text, body)
        print(sid, role, len(quotes), "passages verified, HTML identical:", sha(raw) == p["sha256"], flush=True)
        sleep(1)
    jaco = [q for q in spans if q["site_id"] == "SITE-000420"]
    def plant(text, body):
        page_text("SITE-000420", "live", jaco, text, body)
    phrase = jaco[-1]["quote"]
    example = " " * int(jaco[0]["offset"]) + jaco[0]["quote"]
    example = example.ljust(int(jaco[-1]["offset"])) + phrase
    plant(example, example)
    reject("heading alone", plant, example, "JACO manufactures")
    reject("tools only", plant, example.replace(phrase, "tools and molds"), example)
    reject("truncated", plant, example[:-1], example)
    reject("shifted", plant, " " + example, example)
    reject("stale capture", archive, index["SITE-000420", "archive"]["url"].replace("20260809", "20200809"),
           admit["SITE-000420"]["url"])
    reject("swapped page", archive, index["SITE-000420", "archive"]["url"], admit["SITE-000418"]["url"])


def expected(old, sites, owners):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    require(sha(pins) == SEAL, "changed input pins")
    helpers["inputs"](pins, ROOT)
    packet = pm.read_rows(HERE / "packet.csv")
    scope(packet, old)
    admit = {r["site_id"]: r for r in packet if r["decision"] == "admit"}
    evidence = pm.index_unique(pm.read_rows(ROOT / "data/evidence_sites_OH.csv"), "evidence_id")
    basis = pm.read_rows(ROOT / "data/value_basis.csv")
    hidden = value_basis.withheld_keys(basis)
    cap_ids = set(pm.index_unique(old, "capability_id")) | reserved_ids(ROOT / "tasks")["CAP"]
    require("CAP-001000–001999".encode() in git("show", f"{BASE}:tasks/QUEUE.md"), "check earlier reservation")
    first = 1 + max(1999, max(int(cid[4:]) for cid in cap_ids))
    key = lambda r: (r["site_id"], r["capability_type"], r["term"])
    occupied = unique(old, key, "prior claim")
    require(TERM in pm.vocabulary(ROOT / "scripts/validate.py")["process"], "outside shared vocabulary")

    def bind(c, r, ev):
        sid, axis, term = key(c)
        require(("sites", sid, "processes", term) not in hidden, f"{sid}: withheld")
        require(sid in admit and r == admit[sid] and (axis, term) == ("process", TERM)
                and c["source_ref"] == r["url"] and c["provenance"] == "company_disclosed"
                and c["observed_date"] == DAY and not c["withdrawn_date"], "wrong disclosure")
        site, org = sites[sid], owners[r["org_id"]]
        require(c["org_id"] == site["org_id"] == r["org_id"] and org["status"] == "active"
                and not org["successor_org_id"] and site["operating_status"] == "active"
                and site["county"] in PIC18 and site["state"] == "OH" and site["verification_tier"] in pm.TIERS
                and term in pm.tokens(site["processes"]), f"{sid}: operator or site")
        require(ev["evidence_id"] == r["address_evidence_id"] and ev["record_table"] == "sites"
                and ev["record_id"] == sid and ev["claim_type"] == "address"
                and not gate.web_street_reason(site["street_address"], ev["claim_detail"])
                and site["city"] in ev["claim_detail"] and site["zip"] in ev["claim_detail"], f"{sid}: wrong address")
        local = [s for s in sites.values() if s["state"] == "OH" and s["city"] == site["city"]]
        require(sum(s["org_id"] == site["org_id"] for s in local) == 1 and
                sum(bool(s["street_address"]) and same_street(site["street_address"], s["street_address"])
                    for s in local) == 1, f"{sid}: ambiguous premises")
        require(key(c) not in occupied, f"{sid}: duplicate or withdrawn")

    additions, claims = [], []
    for sid, r in admit.items():
        cid = f"CAP-{first+len(additions):06d}"
        require(cid == r["capability_id"] and cid not in cap_ids, "allocation")
        c = dict(capability_id=cid, site_id=sid, org_id=r["org_id"], capability_type="process", term=TERM,
                 provenance="company_disclosed", source_ref=r["url"], observed_date=DAY, withdrawn_date="",
                 created_by="codex " + HERE.name, notes=r["scope"])
        bind(c, r, evidence[r["address_evidence_id"]])
        additions.append(c)
        claims.append(dict(zip(helpers["CLAIMS"], ("site_capabilities", cid, "term", "verified", ""))))
    r = admit["SITE-000361"]
    ev, c = evidence[r["address_evidence_id"]], additions[1]
    for label, change in [("held", dict(site_id="SITE-001891")), ("sibling", dict(site_id="SITE-000362")),
                          ("operator", dict(org_id="ORG-000039")), ("unsupported term", dict(term="insert_overmolding")),
                          ("no URL", dict(source_ref="")), ("permit", dict(provenance="government_filing")),
                          ("withdrawal", dict(withdrawn_date=DAY)), ("old observation", dict(observed_date="2020-01-01"))]:
        reject(label, bind, dict(c, **change), r, ev)
    reject("wrong address", bind, c, r, evidence["EVD-150343"])
    reject("orphan", bind, c, r, dict(ev, record_id="SITE-000362"))
    occupied[key(c)] = c
    reject("duplicate", bind, c, r, ev)
    occupied[key(c)] = dict(c, withdrawn_date=DAY)
    reject("retired claim", bind, c, r, ev)
    return additions, csv_bytes(claims, helpers["CLAIMS"]), admit


def consumers(old, additions, sites, owners, original, actual):
    data = ROOT / "data"
    programs = pm.read_rows(data / "programs.csv")
    vocab = pm.vocabulary(ROOT / "scripts/validate.py")

    def matches(rows):
        report = pm.match(sites.values(), programs, owners.values(), rows, vocab)
        return unique(report["matches"], lambda m: (m["site_id"], m["program_id"]), "site/program pair")

    before, after = matches(old), matches(list(parse(actual)))
    require(pm.report(ROOT)["matches"] == list(after.values()), "published matcher differs")
    wanted = dict(before)
    for c in additions:
        sid, cid = c["site_id"], c["capability_id"]
        pairs = {(sid, f"PROG-{n:06d}") for n in (2, 8, 22, 24, 25)}
        for pair in pairs:
            m = after.get(pair)
            require(m and m["operator_id"] == c["org_id"], f"missing or wrong operator at {pair}")
            # Preserve prior terms and evidence, including Landmark's four overlaps.
            prev = before.get(pair, {})
            proof = {k: c[k] for k in ("capability_id", "capability_type", "term", "provenance", "source_ref", "observed_date")}
            wanted[pair] = dict(prev or m, exact_terms=prev.get("exact_terms", []) + [dict(axis="process", term=TERM)],
                                capability_evidence=prev.get("capability_evidence", []) + [proof])
        reverse = [dict(x, withdrawn_date=DAY) if x == c else x for x in additions]
        reverted = {k: v for k, v in after.items() if k not in pairs}
        reverted.update({k: before[k] for k in pairs & before.keys()})
        require(matches(old + reverse) == reverted, f"{cid}: reversal")
        print(cid, "new pairs", len(pairs - before.keys()), "prior pairs strengthened", len(pairs & before.keys()))

    def counts(rows):
        return len(rows), len({s for s, _ in rows}), len({m["operator_id"] for m in rows.values()})

    require(after == wanted and counts(before) == (392, 80, 72) and counts(after) == (428, 87, 79),
            "lost, changed or unrelated pairs")
    print("Ohio program pairs, sites, operators", counts(before), "->", counts(after))
    extra = {(c["org_id"], owners[c["org_id"]]["legal_name"], "process", TERM, 1, DAY) for c in additions}
    with TemporaryDirectory() as folder:
        root = Path(folder)
        shutil.copytree(data, root / "data")
        current = rollup(root)
        (root / CAPS).write_bytes(original)
        baseline = rollup(root)
        withdrawn = [dict(c, withdrawn_date=DAY) for c in additions]
        (root / CAPS).write_bytes(original + csv_bytes(withdrawn, old[0], with_header=False))
        require(rollup(root) == baseline, "withdrawn claims reached rollup")
    require(current == baseline | extra and len(current) == len(baseline) + 8, "lost or unrelated rollup")
    print("All organization/type/term groups", len(baseline), "->", len(current), "->", len(baseline), "on withdrawal")


def main():
    data = ROOT / "data"
    original = git("show", f"{BASE}:{CAPS}")
    old = list(parse(original))
    sites = pm.index_unique(value_basis.table_rows(data, "sites"), "site_id")
    owners = pm.index_unique(value_basis.table_rows(data, "organizations") + pm.read_rows(data / "ecosystem.csv"), "org_id")
    additions, claims, admit = expected(old, sites, owners)
    full = original + csv_bytes(additions, old[0], with_header=False)
    actual = (ROOT / CAPS).read_bytes()
    reject("row loss", compare, CAPS, full.rsplit(b"\n", 2)[0] + b"\n", full)
    reject("swap", compare, CAPS, full.replace(b"CAP-002005", b"CAP-002006"), full)
    compare(CAPS, actual, full)
    compare("claims", (HERE / "CLAIMS_CHECKED.csv").read_bytes(), claims)
    require(git("diff", "--name-only", BASE, "--", "data").decode().splitlines() == [CAPS]
            and not git("ls-files", "--others", "--", "data"), "unexpected data changes")
    consumers(old, additions, sites, owners, original, actual)
    replay(admit, owners)
    print("PASS 9 sites reviewed, 8 capabilities, 1 certificate held, complete data delta and both consumers")


if __name__ == "__main__":
    main()
