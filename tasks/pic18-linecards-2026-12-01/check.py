"""Replay and append the sealed distributor–producer offers."""
import argparse
import csv
import gzip
import hashlib
import importlib.util
import io
import re
import subprocess
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from check_evidence_binding import (ARCHIVE_RE, PROOF_COLS, capture_text, claim_sha256,
                                     host_path, own_domain, same_page)

LABEL=f"codex {HERE.name}"
OBSERVED="2026-12-01"
COLUMNS=("offer_id","from_org_id","to_org_id","producer_name_quoted","line_quoted",
         "territory_quoted","evidence_id","observed_date","created_by","notes")
INPUTS=("ADMITTED.csv","RULING_READS.csv","HELD.csv","FRAME.csv","NEGATIVES.csv","PREREG-SCALE.md","MEASUREMENT.md")
PRIVATE=re.compile(r"[\w.+-]+@[\w.-]+\.[a-z]{2,}|(?<!\d)(?:\+?1[-. ]*)?\(?\d{3}\)?[-. ]*\d{3}[-. ]*\d{4}(?!\d)",re.I)
FIELD="line_quoted"
SHA=hashlib.sha256


def git(*args):
    return subprocess.check_output(["git","-C",str(ROOT),*args])


def decode(raw):
    result=csv.DictReader(io.StringIO(raw.decode(),newline=""))
    return list(result.fieldnames or ()),list(result)


def encode(columns, rows):
    out=io.StringIO(newline="")
    w=csv.DictWriter(out,columns,lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return out.getvalue().encode()


def key(s):
    return " ".join(s.casefold().split())


def inputs():
    return "".join(f"{SHA((HERE/name).read_bytes()).hexdigest()}  {(HERE/name).relative_to(ROOT)}\n" for name in INPUTS).encode()


def witness(p,captures,held):
    url, source=p["archive_url"],p["source_url"]
    m=ARCHIVE_RE.fullmatch(url)
    if not m or not m[2] or not same_page(m[3],source):
        raise ValueError("archive does not identify the cited page")
    website=held.get("website","")
    if not website or not own_domain(host_path(source,preserve_path=True),host_path(website,preserve_path=True)):
        raise ValueError("source is outside the distributor's held website")
    day=f"{m[1][:4]}-{m[1][4:6]}-{m[1][6:8]}"
    if not "2024-12-01"<=day==p["capture_date"] or day>OBSERVED:
        raise ValueError("archive date is out of range")
    sha=p["archive_sha256"]
    if not re.fullmatch(r"[0-9a-f]{64}",sha):
        raise ValueError("capture hash is malformed")
    raw=(captures/(sha+".html")).read_bytes()
    if SHA(raw).hexdigest()!=sha:
        raise ValueError("archive byte digest differs")
    text=capture_text(raw)
    quote=p["quote"]
    start=int(p["quote_offset"])
    if start<0 or len(quote)<20 or PRIVATE.search(quote) or "█" in quote or text[start:start+len(quote)]!=quote:
        raise ValueError("claim quote does not replay")
    lines=p["lines"].split("; ")
    if not p["producer"] or not all(lines) or any(term not in quote for term in (p["producer"],*lines,p["territory"])):
        raise ValueError("quote lacks the producer, line or territory")
    return day


def unique_pairs(rows):
    pairs=set()
    for r in rows:
        ident=r["org_id"],key(r["producer"])
        if ident in pairs:
            raise ValueError("duplicate distributor–producer")
        pairs.add(ident)
    return pairs


def plants(p,captures,org):
    for edits,why in (({"quote":"No such witness exists in the archived page."},"claim quote"),
                      ({"source_url":"https://outside.invalid/"}, "archive does not identify"),
                      ({"lines":"Outside line name"}, "quote lacks"),
                      ({"capture_date":"2020-12-01"}, "archive date")):
        try:
            witness(dict(p,**edits),captures,org)
        except ValueError as e:
            assert why in str(e),str(e)
        else:
            raise AssertionError("bad witness accepted")
    try:
        unique_pairs([p,p])
    except ValueError:
        pass
    else:
        raise AssertionError("duplicate pair accepted")


def reproduce(ref,captures):
    read=lambda path: git("show",f"{ref}:{path}")
    paths=git("ls-tree","--name-only","-r",ref,"data").decode().splitlines()
    known={}
    exact=defaultdict(set)
    shards={}
    for path in paths:
        if not (path.startswith("data/organizations_") or path=="data/ecosystem.csv"):
            continue
        for r in decode(read(path))[1]:
            oid=r["org_id"]
            assert oid not in known
            known[oid]=r
            if path.startswith("data/organizations_"):
                shards[oid]=path.replace("organizations_","evidence_organizations_")
            for s in [r["legal_name"],*r.get("trade_names","").split(";")]:
                if key(s):
                    exact[key(s)].add(oid)
    frame=decode((HERE/"FRAME.csv").read_bytes())[1]
    frame_ids={r["org_id"] for r in frame}
    if not len(frame_ids)==len(frame)==27 or not frame_ids<=shards.keys():
        raise ValueError("pinned frame does not reconcile")
    selected=decode((HERE/"ADMITTED.csv").read_bytes())[1]
    unique_pairs(selected)
    if not 0 < len(selected) <= 1000:
        raise ValueError("admission packet is empty or over the evidence cap")
    control=decode((HERE/"NEGATIVES.csv").read_bytes())[1]
    if any(r["gemini"]==r["codex"]=="STATED" for r in control):
        raise ValueError("dual accepted control")
    if any(int(r["scale_n"]) and not any(c["org_id"]==r["org_id"] and c["gemini"] and c["codex"] for c in control) for r in selected):
        raise ValueError("scale offer lacks a completed unit control")
    existing={p:decode(read(p)) for p in paths if p.startswith("data/evidence_")}
    max_id=max(int(r["evidence_id"].split("-")[1]) for _,rr in existing.values() for r in rr)
    offer_path="data/line_offers.csv"
    offer_prior=b""
    old_pairs=set()
    offer_max=0
    if offer_path in paths:
        offer_prior=read(offer_path)
        cols, previous=decode(offer_prior)
        assert tuple(cols)==COLUMNS and offer_prior.endswith(b"\n")
        old_pairs={(r["from_org_id"],key(r["producer_name_quoted"])) for r in previous}
        offer_max=max((int(r["offer_id"].split("-")[1]) for r in previous),default=0)
    if old_pairs & unique_pairs(selected):
        raise ValueError("selected pair is already present in the base")
    archive_path="data/archive_links.csv"
    archive_fields, archives=decode(read(archive_path))
    support=defaultdict(list)
    for row in decode((HERE/"RULING_READS.csv").read_bytes())[1]:
        support[row["org_id"],row["producer"]].append(row)
    evidence=defaultdict(list)
    proofs=[]
    offers=[]
    claims=[]
    bases=[]
    chosen_producers=Counter()
    fknown=set()
    for idx,p in enumerate(sorted(selected,key=lambda r:(r["org_id"],key(r["producer"]))),1):
        oid=p["org_id"]
        if oid not in frame_ids:
            raise ValueError("distributor is outside the pinned frame")
        wanted=exact[key(p["producer"])]-{oid}
        producer=next(iter(wanted)) if len(wanted)==1 else ""
        if producer:
            pair=oid,producer
            if pair in fknown:
                raise ValueError("two quoted producer names resolve to one held pair")
            fknown.add(pair)
        day=witness(p,captures,known[oid])
        supporting=support[(oid,p["producer"])]
        if Counter(row["source"] for row in supporting)!=Counter({k:int(p[k+"_n"]) for k in ("pilot","scale") if int(p[k+"_n"])}):
            raise ValueError("reader support does not reconcile to the offer")
        observed_lines=set()
        for row in supporting:
            for col in ("gemini_quote","codex_quote"):
                if not row[col] or row[col] not in p["quote"] or PRIVATE.search(row[col]):
                    raise ValueError("reader quote does not replay inside published quote")
            observed_lines.update(row["lines"].split("; "))
        if observed_lines != set(p["lines"].split("; ")):
            raise ValueError("readers do not cover each published line")
        eid=f"EVD-{max_id+idx:06d}"
        offer=f"OFFER-{offer_max+idx:06d}"
        row=dict(evidence_id=eid,record_table="organizations",record_id=oid,claim_type="offers_line_from",
                 claim_detail="offers_line_from; quote: "+p["quote"],source_class="own_site",source_ref=p["source_url"],
                 observed_date=OBSERVED,tier_effect="supports_U",created_by=LABEL,notes="",address_role="")
        evidence[shards[oid]].append(row)
        url=p["archive_url"]
        archives.append(dict(evidence_id=eid,archive_ref=url.replace("id_/","/",1),captured_at=day,created_by=LABEL))
        proofs.append(dict(evidence_id=eid,record_id=oid,claim_sha256=claim_sha256(row),capture=url,capture_date=day,
                           reader_date=OBSERVED,capture_sha256=p["archive_sha256"],quote_offset=p["quote_offset"],
                           verdict="VERIFIED",reader_family="Gemini 4 Hydrogen"))
        offers.append(dict(offer_id=offer,from_org_id=oid,to_org_id=producer,producer_name_quoted=p["producer"],
                           line_quoted=p["lines"],territory_quoted=p["territory"],evidence_id=eid,observed_date=OBSERVED,
                           created_by=LABEL,notes=""))
        claims.append(dict(table="line_offers",record_id=offer,field=FIELD,verdict="STATED",evidence_id=eid))
        bases.append(dict(table="line_offers",record_id=offer,field=FIELD,basis="stated",evidence_id=eid))
        chosen_producers[producer]+=1
    archive_raw=read(archive_path)
    assert archive_raw.endswith(b"\n")
    files={archive_path:archive_raw+encode(archive_fields,archives[-len(offers):]).split(b"\n",1)[1],
           offer_path:offer_prior+encode(COLUMNS,offers).split(b"\n",1)[1] if offer_prior else encode(COLUMNS,offers)}
    for path,new in evidence.items():
        cols,old=existing[path]
        old_raw=read(path)
        assert old_raw.endswith(b"\n")
        files[path]=old_raw+encode(cols,new).split(b"\n",1)[1]
    for name,cols,rr in (("BINDING_PROOF.csv",PROOF_COLS,proofs),
                         ("CLAIMS_CHECKED.csv",("table","record_id","field","verdict","evidence_id"),claims),
                         ("BASIS.csv",("table","record_id","field","basis","evidence_id"),bases)):
        files[str((HERE/name).relative_to(ROOT))]=encode(cols,rr)
    files[str((HERE/"INPUTS.sha256").relative_to(ROOT))]=inputs()
    plants(selected[0],captures,known[selected[0]["org_id"]])
    return files,chosen_producers,offers


def fetch_archives(rows, folder, request=None):
    reference = HERE.parent / "pic18-materials-ownsite-2026-12-01" / "check.py"
    spec = importlib.util.spec_from_file_location("materials_archive_replay", reference)
    source = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(source)
    return source.fetch_archives(rows, folder, request)


def live_hash_plant(folder):
    body = b"<main><p>Planted archive body.</p></main>"
    item = dict(capture="https://web.archive.org/web/20261201120000id_/https://example.org/",
                capture_sha256=SHA(body).hexdigest())
    response = dict(code=200, exit=0, raw=gzip.compress(body + b" different"))
    try:
        fetch_archives([item], folder, lambda url, delay: response)
    except ValueError as e:
        if str(e) != "fetched Wayback SHA-256 mismatch":
            raise
    else:
        raise AssertionError("planted fetched Wayback SHA-256 mismatch was accepted")


def main():
    p=argparse.ArgumentParser()
    p.add_argument("--captures", type=Path, help="offline replay against already verified decoded captures")
    p.add_argument("--base",default=(HERE/"BASE").read_text().strip())
    p.add_argument("--apply",action="store_true")
    p.add_argument("--backups",type=Path)
    args=p.parse_args()
    with tempfile.TemporaryDirectory(prefix="atlas-line-offer-replay-") as tmp:
        download = Path(tmp)
        live_hash_plant(download)
        if args.captures:
            replay(args, args.captures)
        else:
            pinned = [dict(capture=r["archive_url"], capture_sha256=r["archive_sha256"])
                      for r in decode((HERE / "ADMITTED.csv").read_bytes())[1]]
            count = fetch_archives(pinned, download)
            print(f"Fetched and hash-verified {count} distinct pinned Wayback id_ captures.")
            replay(args, download)


def replay(args, captures):
    expected,counts,offers=reproduce(args.base,captures)
    if args.apply:
        if not args.backups:
            p.error("--apply needs --backups")
        for path in expected:
            repo=ROOT/path
            if path.startswith("data/") and repo.exists():
                if repo.read_bytes()!=git("show",f"{args.base}:{path}"):
                    raise ValueError(f"{path} differs from base")
                backup=args.backups/path
                backup.parent.mkdir(parents=True,exist_ok=True)
                backup.write_bytes(repo.read_bytes())
        for path,data in expected.items():
            (ROOT/path).write_bytes(data)
    else:
        for path,data in expected.items():
            if (ROOT/path).read_bytes()!=data:
                raise ValueError(f"{path} differs from the expected integration")
    print(f"{len(offers)} line-offer pairs. {len(offers)-counts['']} held producer links. {counts['']} quoted-only producer pairs. 6/6 plants caught.")
    print("Offers per distributor",dict(sorted(Counter(r["from_org_id"] for r in offers).items())))


if __name__=="__main__":
    main()
