"""Replay three organization EINs against the sealed EFAST2 and ITA files."""
import argparse
import csv
from hashlib import sha256
import io
from pathlib import Path
import re
import runpy
from zipfile import ZipFile

if not __debug__:
    raise SystemExit("Run without -O")

HERE = Path(__file__).resolve().parent
prior = runpy.run_path(str(HERE.parent / "pic18-direct-epa-2026-12-12/check.py"))
git, rows, encode, reject, gate, m = (prior[k] for k in ("git", "rows", "encode", "reject", "gate", "m"))
BASE = "50f0c8469d6bbff478a4c78e3b97855b25c877f4"
TABLE = "data/registry_links.csv"
TOTALS = (232197, 227009, 186089, 764636, 800594, 775905, 394234, 398620, 400288,
          214978, 259758, 289534, 290475, 293391, 317978, 346799)  # INPUTS order
BOX = {"2024:222262", "2025:207382", "2025:332968"}
SITES = {"ORG-000225": "SITE-000239", "ORG-001710": "SITE-001786", "ORG-001933": "SITE-001927"}


def loose(title):
    return gate.name_key(re.sub(r"\bL\.L\.C\b", "LLC", title, flags=re.I)).replace(" ", "")


def digits(code):  # Veto search only. EFAST2 proof always compares the original string.
    return re.sub("[^0-9]", "", code).zfill(9)


def scan(store, idx, codes):
    pins = (HERE / "INPUTS.sha256").read_bytes()
    assert sha256(pins).hexdigest() == "19c1dab6a4c289a784fb6b26e47e3219165edd09951bc10ee56385cc021a7ac7"
    aliases = {k.replace(" ", "") for s in SITES.values() for k in idx.held_keys("sites", s)}
    streets = {m.street_key(idx.sites[s]["street_address"]) for s in SITES.values()}
    csv.field_size_limit(8 << 20)
    for entry, total in zip(pins.decode().splitlines(), TOTALS, strict=True):
        seal, file = entry.split("  ")
        ita, sf = "/osha/" in file, "_SF_" in file
        with (store / file).open("rb") as f:
            prior["verify_archive"](f, seal)
            f.seek(0)
            if file.endswith(".zip"):
                z = ZipFile(f)
                member, = [x for x in z.namelist() if x.lower().endswith(".csv")]
                f = z.open(member)
            enc = "cp1252" if "CY2018" in file else "utf-8-sig"
            it = csv.reader(io.TextIOWrapper(f, encoding=enc, newline=""), strict=True)
            h = next(it)
            assert len(h) == len(set(h))
            titles = ["establishment_name", "company_name"] if ita else (
                ["SF_SPONSOR_NAME", "SF_SPONSOR_DFE_DBA_NAME", "SF_LAST_RPT_SPONS_NAME"] if sf else
                ["SPONSOR_DFE_NAME", "SPONS_DFE_DBA_NAME", "LAST_RPT_SPONS_NAME"])
            names = list(map(h.index, titles))
            ids = [i for i, k in enumerate(h) if k.upper().endswith("EIN")]
            ein = h.index("ein" if ita else "SF_SPONS_EIN" if sf else "SPONS_DFE_EIN")
            prefix = "SF_SPONS_" if sf else "SPONS_DFE_MAIL_"
            places = [""] if ita else [prefix + "US_", "SF_SPONS_LOC_US_" if sf else "SPONS_DFE_LOC_US_"]
            roads = [(h.index(p+"STATE"), h.index(p+"ADDRESS1")) if p else
                     (h.index("state"), h.index("street_address")) for p in places]
            for n, row in enumerate(it, 1):
                assert len(row) == len(h), (file, n)
                if not (any(row[i] and digits(row[i]) in codes for i in ids)
                        or any(row[i] and loose(row[i]) in aliases for i in names)
                        or any(row[i] == "OH" and m.street_key(row[j]) in streets for i, j in roads)):
                    continue
                assert ita or sf, "competing full form"
                r = dict(zip(h, row))
                if sf:
                    assert not any(v for k, v in r.items() if k.startswith(("SF_SPONS_LOC_", "SF_SPONS_FOREIGN_",
                                   "SF_LAST_RPT_SPONS_"))), "other sponsor or location"
                    addr = [r["SF_SPONS_US_"+k] for k in ("ADDRESS1", "ADDRESS2", "CITY", "STATE", "ZIP")]
                else:
                    addr = [r["street_address"], "", r["city"], r["state"], r["zip_code"]]
                yield (Path(file).stem, n, row[names[0]], row[names[1]], row[ein], *addr)
            assert n == total, file
            print(Path(file).name, n)


def judge(idx, codes, record):
    file, n, title, alt, code, street, unit, city, state, postal = record
    sf = file.startswith("F_5500_SF_")
    key = f"{file.split('_')[3]}:{n}" if sf else ""
    owners = [o for o in SITES if gate.squash(title) == gate.squash(idx.orgs[o]["legal_name"])]
    assert len(owners) == 1 and (not alt or not sf and gate.squash(alt) == gate.squash(title)), "operator"
    oid, = owners
    expected = codes[oid]
    assert code == expected or (not sf and code in ("", expected.lstrip("0"))), "EIN"
    site = idx.sites[SITES[oid]]
    assert state == "OH" and m.same_zip5(postal, site["zip"]) and not gate.strict_place_reason(
        site, f"{street}, {city}, {state} {postal}"), "locality"
    if key in BOX:
        assert oid == "ORG-000225" and re.fullmatch(r"P\.O\. BOX \d+", unit or street, re.I), "mail"
        if not unit:
            assert key.startswith("2025:")
            return
    else:
        assert not unit, "second line"
    held = site["street_address"]
    assert "," not in street and m.same_street(held, street) and m.designators_compare(held, street) == "equal", "street"
    if sf and key not in BOX:
        return oid, key


def unclaimed(registry, codes):
    assert not any(r["registry"].startswith("EIN") and (r["org_id"] in codes or
                   digits(r["registry_id"]) in codes.values()) for r in registry), "held EIN"


def reconcile(idx, codes, found, expected):
    assert sorted(filter(None, (judge(idx, codes, r) for r in found))) == expected, "proof rows"
    # Pin every selected business field and locator, including the records that cannot supply a link.
    assert sha256(encode(found)).hexdigest() == "2d4500816dae1af59e2a0240fe630a96f3a8d9a55aa96e95cc71b50796b2bbe3", "challenge rows"


def delta(before, after, suffix):
    assert after.endswith(suffix) and after[:-len(suffix)] == before, "append or reversal"


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--store", type=Path, required=True)
    args = ap.parse_args()
    assert not git("status", "--porcelain"), "use the clean pass head"
    git("merge-base", "--is-ancestor", BASE, "HEAD")
    files = {"check.py", "packet.csv", "INPUTS.sha256", "README.md"}
    paths = git("diff", "--no-renames", "--name-only", BASE, "HEAD").decode().splitlines()
    assert set(paths) == {TABLE, "tasks/QUEUE.md"} | {f"tasks/{HERE.name}/{f}" for f in files}
    assert sha256(git("show", "HEAD:tasks/QUEUE.md")).hexdigest() == "10c47da76f3e183c1a84259c69ff4bd5f9a487229c35393a9eac9c9ee40b98ad"
    packet = (HERE / "packet.csv").read_bytes()
    assert sha256(packet).hexdigest() == "dcefda90b7d6586942d8f92447c80763af4f58d2ff7f696534ad08ea25dd3091", "packet"
    links = rows(packet)
    codes = {r["org_id"]: r["registry_id"] for r in links}
    assert codes.keys() == SITES.keys() and len(set(codes.values())) == len(links) == 3
    assert all(re.fullmatch("[0-9]{9}", x) and len(set(x)) > 2 and x not in ("123456789", "987654321")
               for x in codes.values())
    before, after = git("show", BASE+":"+TABLE), git("show", "HEAD:"+TABLE)
    assert len(rows(before)) == 8099 and after == Path(TABLE).read_bytes()
    for ref in ("31273fe4^", "31273fe4", "3ce1cc73", BASE):
        unclaimed(rows(git("show", ref+":"+TABLE)), codes)
    source, = [r for r in rows(Path("docs/sources_registry.csv").read_bytes()) if r["source_id"] == "dol-form-5500"]
    suffix = encode([[o, "EIN", n, "form5500_sf_sponsor_name+site_street", source["last_pull"], ""]
                     for o, n in codes.items()])
    assert suffix == encode([list(r.values())[:6] for r in links])
    delta(before, after, suffix)
    idx = gate.Index.load()
    for oid, sid in SITES.items():
        org, site = idx.orgs[oid], idx.sites[sid]
        assert org["status"] == site["operating_status"] == "active" and not org["successor_org_id"]
        assert site["county"] in prior["old"]["PIC18"] and site["verification_tier"] in ("A", "B", "C")
        assert site["state"] == "OH" and site["org_id"] == oid
        assert idx.street_sites(m.street_key(site["street_address"])) == {sid}
        assert not prior["old"]["historical_name"](org["legal_name"], [org["notes"], site["notes"]])
        names = idx.held_keys("sites", sid)
        assert not names & idx.parent_keys("sites", sid)
        assert {k for k in idx.orgs if names & idx.org_keys(k)} == {oid}
        assert {k for k in idx.sites if names & idx.held_keys("sites", k)} == {sid}
    expected = sorted((r["org_id"], key) for r in links for key in r["sf_rows"].split(";"))
    found = list(scan(args.store, idx, set(codes.values())))
    reconcile(idx, codes, found, expected)
    r = next(x for x in found if x[4].startswith("0"))
    assert r[4] == codes["ORG-001710"] and found[0][4] == codes["ORG-000225"]
    for pos, value, reason in [(2, "Other Corp", "operator"), (4, r[4][1:], "EIN"), (4, found[0][4], "EIN"),
                               (5, "1 Other Rd", "street"), (6, "Suite 1", "second line"), (9, "00000", "locality")]:
        reject(reason, judge, idx, codes, (*r[:pos], value, *r[pos+1:]))
    mail = next(x for x in found if x[1] == 207382)
    reject("street", judge, idx, codes, (*found[0][:5], mail[5], *found[0][6:]))
    reject("held EIN", unclaimed, [dict(links[0], org_id="ORG-000001")], codes)
    for bad in (found[1:], found+[found[0]]):
        reject("proof rows", reconcile, idx, codes, bad, expected)
    reject("challenge rows", reconcile, idx, codes, found[:-1], expected)
    for bad in (before, after+suffix, after[1:]):
        reject("append or reversal", delta, before, bad, suffix)
    print("PASS 16 sources, 11 SF street matches for 3 organizations, 19 exclusions, 8099 + 3 links, reversal and controls")


if __name__ == "__main__":
    main()
