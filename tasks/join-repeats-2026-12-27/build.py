#!/usr/bin/env python3
"""Join 18 company records that are named after one plant to the company that OSHA's filings name at that plant (ATLAS-84).

  build.py packet --store DIR   reads OSHA's Form 300A files and writes packet.csv, one line per pair
  build.py apply [--data DIR]   marks each repeat merged and moves its plant to the company; a second run changes nothing
"""
import argparse, csv, io, re, sys, zipfile
from collections import defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402  name_key, record_names, filing_words: the repo's one reading of a name
from matching import same_street  # noqa: E402
from shard_io import append_sorted  # noqa: E402

DATE, BY = "2026-12-27", "claude-code join-repeats-2026-12-27"
FILES = ("ITA_300A_Summary_Data_2023.zip", "ITA_300A_Summary_Data_2024.zip", "ITA_300A_Summary_Data_2025_partial.csv")
PAIRS = {f"ORG-{a}": f"ORG-{b}" for a, b in (p.split(":") for p in """
006153:000004 006233:000004 006247:000905 006237:005044 006244:003215 006245:002336 006246:000933 006249:004944 006235:000523 006163:006162
006144:001124 006177:004369 006226:004209 006136:001408 002367:002401 002418:002344 002427:002772 007066:007015""".split())}
WITHDRAWN = {"ORG-006141": "the plant's own certificate names another legal company, Sound Plastics LLC"}   # one company to the second reader, and still not joined
PACKET = "retired,retired_name,survivor,survivor_name,site_id,street,city,state,filing_year,record_id,file,filed_company,filed_plant,filed_street,filed_city,other_companies_there".split(",")


def table(path):
    with open(path, encoding="utf-8", newline="") as fh:
        return list(csv.DictReader(fh))


def shards(data, stem):
    return {r[stem[:-1].replace("organization", "org") + "_id"]: (p, r) for p in sorted(data.glob(stem + "_*.csv")) if not p.stem.endswith("_all") for r in table(p)}


def filings(store):
    for name in FILES:
        raw = Path(store) / name
        if raw.suffix == ".zip":
            with zipfile.ZipFile(raw) as z:
                (member,) = [n for n in z.namelist() if n.endswith(".csv")]
                text = z.read(member).decode("utf-8", "replace")
        else:
            text = raw.read_text(encoding="utf-8", errors="replace")
        for r in csv.DictReader(io.StringIO(text, newline="")):
            yield name, {k.lower().lstrip("\ufeff"): (v or "").strip() for k, v in r.items() if k}


def packet(store, data):
    """The latest filing at each plant's street whose company field is the main company's own name, and every other company name filed there."""
    orgs, sites = shards(data, "organizations"), shards(data, "sites")
    at = {sid: r for sid, (_, r) in sites.items() if r["org_id"] in PAIRS}
    found, by_place = defaultdict(list), defaultdict(list)
    for r in at.values():
        by_place[r["state"], re.match(r"\d+", r["street_address"])[0]].append(r)
    for name, f in filings(store):
        number = re.match(r"\d+", f["street_address"])
        for s in by_place.get((f["state"], number[0]), ()) if number else ():
            if same_street(s["street_address"], f["street_address"]) and (gate.squash(f["city"]) == gate.squash(s["city"]) or f["zip_code"][:5] == s["zip"][:5] != ""):
                found[s["site_id"]].append((name, f))
    out = []
    for old, new in PAIRS.items():
        (site,) = [s for s in at.values() if s["org_id"] == old]
        own = {gate.filing_words(n) for n in gate.record_names(orgs[new][1])}
        same = [(n, f) for n, f in found[site["site_id"]] if gate.filing_words(f["company_name"]) in own]
        if not same:
            sys.exit(f"{old}: no filing at {site['street_address']} names {orgs[new][1]['legal_name']}; filed: {sorted({f['company_name'] for _, f in found[site['site_id']]})}")
        name, f = max(same, key=lambda x: (x[1]["year_filing_for"], int(x[1]["id"])))
        others = sorted({f"{g['company_name']} ({g['year_filing_for']})" for _, g in found[site["site_id"]] if g["company_name"] and gate.filing_words(g["company_name"]) not in own})
        out.append(dict(zip(PACKET, (old, orgs[old][1]["legal_name"], new, orgs[new][1]["legal_name"], site["site_id"], site["street_address"], site["city"], site["state"], f["year_filing_for"], f["id"], name,
                                     f["company_name"], f["establishment_name"], f["street_address"], f["city"], ";".join(others)))))
    return out


def write(path, header, rows, eol="\n"):
    with open(path, "w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, header, lineterminator=eol)
        w.writeheader()
        w.writerows(rows)


def apply(data, rows):
    """Change the rows in place. Every file is read, changed and written whole, and one that would not come back byte for byte is refused."""
    held = {}
    for p in [q for stem in ("organizations", "sites") for q in sorted(data.glob(stem + "_*.csv")) if not q.stem.endswith("_all")] + [data / "site_capabilities.csv", data / "registry_links.csv"]:
        raw = p.read_bytes().decode("utf-8")
        eol = "\r\n" if "\r\n" in raw else "\n"
        reader = csv.DictReader(io.StringIO(raw, newline=""))
        held[p] = [reader.fieldnames, list(reader), eol, raw]
    org = {r["org_id"]: r for p, h in held.items() if p.stem.startswith("organizations") for r in h[1]}
    site = {r["site_id"]: r for p, h in held.items() if p.stem.startswith("sites") for r in h[1]}
    edges, moved = [], []
    note = lambda r, text: r.update(notes=(r["notes"].rstrip() + " " + text).strip())
    for k in rows:
        old, new, s = org[k["retired"]], org[k["survivor"]], site[k["site_id"]]
        if old["status"] == "merged" and old["successor_org_id"] == k["survivor"] and s["org_id"] == k["survivor"]:
            continue
        if old["status"] != "active" or old["successor_org_id"] or new["status"] != "active" or s["org_id"] != k["retired"]:
            sys.exit(f"{k['retired']}: the records are not as the packet found them")
        filed = f"OSHA ITA Form 300A CY{k['filing_year']} record {k['record_id']} (company \"{k['filed_company']}\", {k['filed_street']}, {k['filed_city']})"
        old.update(status="merged", status_date=DATE, successor_org_id=k["survivor"], last_verified=DATE, sources="; ".join(x for x in (old["sources"], filed) if x))
        note(old, f"Repeat of {k['survivor']} ({new['legal_name']}), joined {DATE}: the plant's own OSHA filing names that company. The row stays; its plant {k['site_id']} moved.")
        note(new, f"Holds the plant of the repeat record {k['retired']} ({old['legal_name']}) since {DATE}.")
        s.update(org_id=k["survivor"], last_verified=DATE)
        note(s, f"Moved {DATE} from the repeat record {k['retired']} to {k['survivor']} ({new['legal_name']}): {filed}.")
        for p in (data / "site_capabilities.csv", data / "registry_links.csv"):
            for r in held[p][1]:
                if r["site_id"] == k["site_id"]:
                    if r["org_id"] != k["retired"]:
                        sys.exit(f"{p.name}: a row for {k['site_id']} names {r['org_id']}")
                    if p.stem == "registry_links":
                        moved.append(dict(table="registry_links", key="|".join((r["org_id"], r["registry"], r["registry_id"], r["site_id"])), reason=f"the plant moved to {k['survivor']}; the link is held there now"))
                    r["org_id"] = k["survivor"]
        edges.append(dict(from_org_id=k["retired"], relationship_type="merged_into", to_org_id=k["survivor"], effective_from="", effective_to="",
                          basis=f"Generated from {k['retired']}.successor_org_id with status=merged. Two records of one company were joined; this is not a merger of two companies, so effective_from is empty.",
                          source_ref=f"organizations.csv: {k['retired']}.successor_org_id + status", created_by=BY, notes=""))
    for p, (header, body, eol, raw) in held.items():
        before = list(csv.DictReader(io.StringIO(raw, newline="")))
        if before != body:
            buf = io.StringIO(newline="")
            w = csv.DictWriter(buf, header, lineterminator=eol)
            w.writeheader(); w.writerows(before)
            if buf.getvalue() != raw:
                sys.exit(f"{p.name}: would not come back byte for byte")
            write(p, header, body, eol)
    if edges:
        top = max(int(r["relationship_id"][4:]) for r in table(data / "relationships.csv"))
        append_sorted(data / "relationships.csv", [e | {"relationship_id": f"REL-{top + n:06d}"} for n, e in enumerate(edges, 1)], "relationship_id")
    return edges, moved


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("step", choices=("packet", "apply"))
    ap.add_argument("--store")
    ap.add_argument("--data", type=Path, default=ROOT / "data")
    a = ap.parse_args()
    if a.step == "packet":
        write(HERE / "packet.csv", PACKET, packet(a.store, a.data))
        return
    edges, moved = apply(a.data, table(HERE / "packet.csv"))
    if edges:
        write(HERE / "REMOVALS.csv", ["table", "key", "reason"], sorted(moved, key=lambda r: r["key"]))
    print(len(edges), "records joined;", len(moved), "registry links moved with their plants")


if __name__ == "__main__":
    main()
