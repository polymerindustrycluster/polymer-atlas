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
from datetime import datetime
from pathlib import Path

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[1]
sys.path.insert(0,str(ROOT/"scripts"))
from check_evidence_binding import (ARCHIVE_RE, PROOF_COLS, capture_text, claim_sha256,
                                     host_path, own_domain, same_page)

LABEL=f"codex {HERE.name}"
READ_DATE="2026-12-01"
RESERVED_OFFSETS={1, 7, 8, 11}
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
    day=datetime.strptime(m[1], "%Y%m%d%H%M%S").date().isoformat()
    if not "2024-12-01"<=day==p["capture_date"] or day>READ_DATE:
        raise ValueError("archive date is out of range")
    if p["observed_date"] != day:
        raise ValueError("offer observed_date differs from its archive capture date")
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
        ident=pair(r)
        if ident in pairs:
            raise ValueError("duplicate distributor–producer")
        pairs.add(ident)
    return pairs


def pair(row):
    return row["org_id"], key(row["producer"])


def whole_line(line, quote):
    return bool(line) and re.search(r"(?<![\w'-])"+re.escape(line)+r"(?![\w'-])", quote) is not None


def check_admission(p, reads, held):
    blocked=held.get(pair(p), set())
    if "" in blocked:
        raise ValueError("admitted pair is present in whole-pair holds")
    if any(key(line) in blocked for line in p["lines"].split("; ")):
        raise ValueError("published line is present in line-level holds")
    cases=defaultdict(dict)
    for r in reads:
        if r["verdict"]!="STATED":
            raise ValueError("admitted pair has a non-STATED reader verdict")
        family=r["family"]
        cell=cases[r["source"],r["case_id"]]
        if family not in {"gemini","codex"} or family in cell:
            raise ValueError("invalid or duplicate reader family")
        cell[family]=r
    witnessed=set()
    counts=Counter()
    published=set(p["lines"].split("; "))
    for (source,_), cell in cases.items():
        if cell.keys() != {"gemini","codex"}:
            raise ValueError("measured pair lacks an independent reader")
        common=published.copy()
        for r in cell.values():
            quote=r["quote"]
            if not quote or r["url"]!=p["source_url"] or quote not in p["quote"] or PRIVATE.search(quote):
                common.clear()
                break
            named={line.strip() for line in r["lines"].split(";")}
            common.intersection_update(line for line in named if whole_line(line,quote))
        if common:
            witnessed.update(common)
            counts[source]+=1
    if witnessed != published:
        raise ValueError("published line is not a whole line named by both readers")
    if Counter(source for source,_ in cases)!=Counter({k:int(p[k+"_reads"]) for k in ("pilot","scale")
                                                     if int(p[k+"_reads"])}):
        raise ValueError("reader receipts do not cover all measured cases for the pair")
    if counts!=Counter({k:int(p[k+"_n"]) for k in ("pilot","scale") if int(p[k+"_n"])}):
        raise ValueError("reader support does not reconcile to the offer")


def allocation(p, offer_max, max_id):
    offset=int(p["offer_id"].removeprefix("OFFER-"))-offer_max
    if offset in RESERVED_OFFSETS:
        raise ValueError("attempted reuse of a dropped offer or evidence ID")
    if offset<=0 or p["evidence_id"]!=f"EVD-{max_id+offset:06d}" or p["offer_id"]!=f"OFFER-{offer_max+offset:06d}":
        raise ValueError("invalid offer and evidence allocation")
    return p["offer_id"],p["evidence_id"]


def rejects(action, reason):
    try:
        action()
    except ValueError as e:
        assert reason in str(e), str(e)
    else:
        raise AssertionError(f"plant accepted: {reason}")


def plants(p,captures,org):
    for edits,why in (({"quote":"No such witness exists in the archived page."},"claim quote"),
                      ({"source_url":"https://outside.invalid/"}, "archive does not identify"),
                      ({"lines":"Outside line name"}, "quote lacks"),
                      ({"capture_date":"2020-12-01"}, "archive date"),
                      ({"observed_date":"2020-12-01"}, "observed_date differs")):
        rejects(lambda: witness(dict(p,**edits),captures,org),why)
    rejects(lambda: unique_pairs([p,p]),"duplicate distributor")
    rejects(lambda: allocation(dict(p,offer_id="OFFER-000001",evidence_id="EVD-483353"),0,483352),
            "attempted reuse")


def reader_plants(p):
    quote="We carry GF 218 WindowMark Blockout Gloss Vinyl."
    full="GF 218 WindowMark Blockout Gloss Vinyl"
    line=dict(p,lines=full,quote=quote,pilot_n="0",scale_n="1",pilot_reads="0",scale_reads="1")
    read=dict(source="scale",case_id="fixture",verdict="STATED",url=p["source_url"],quote=quote,lines=full)
    both=[dict(read,family=family) for family in ("gemini","codex")]
    check_admission(line,both,{})
    rejects(lambda: check_admission(line,[dict(both[0],verdict="NOT_STATED"),both[1]],{}),"non-STATED")
    rejects(lambda: check_admission(line,both,{pair(p): {""}}),"whole-pair holds")
    rejects(lambda: check_admission(dict(line,lines="218 WindowMark Blockout"),both,{}),"whole line")
    rejects(lambda: check_admission(line,[dict(both[0],lines=""),both[1]],{}),"whole line")
    fragment="WindowMar"
    rejects(lambda: check_admission(dict(line,lines=fragment),
                                    [dict(row,lines=fragment) for row in both],{}),"whole line")
    assert not whole_line("",quote), "empty line accepted"
    assert all(whole_line("Acme",f"Acme{mark} line") for mark in ("®","™"))
    rejects(lambda: check_admission(line,both,{pair(p): {key(full)}}),"line-level holds")


def packet_admissions(selected):
    support=defaultdict(list)
    for row in decode((HERE/"RULING_READS.csv").read_bytes())[1]:
        support[pair(row)].append(row)
    held=defaultdict(set)
    for row in decode((HERE/"HELD.csv").read_bytes())[1]:
        held[pair(row)].update(key(item) for item in row["line"].split(";"))
    if support.keys()!=unique_pairs(selected):
        raise ValueError("reader receipt pairs differ from the admission packet")
    for row in selected:
        check_admission(row,support[pair(row)],held)
    reader_plants(selected[0])


def claim_rows(selected, offer_max):
    claims=[dict(table="line_offers",record_id=p["offer_id"],field=FIELD,
                 verdict="STATED",evidence_id=p["evidence_id"])
            for p in sorted(selected,key=lambda row: row["offer_id"])]
    claims.extend(dict(table="line_offers",record_id=f"OFFER-{offer_max+offset:06d}",
                       field=FIELD,verdict="held",evidence_id="")
                  for offset in sorted(RESERVED_OFFSETS))
    return claims



def check_claims(rows, selected, offer_max):
    if rows!=claim_rows(selected,offer_max):
        raise ValueError("claims ledger differs from admitted and held offers")


def claims_plant(selected, offer_max):
    """A held claim row that carries an evidence ID must fail the ledger check (PR #595 review, Gemini r1)."""
    bad=[dict(r) for r in claim_rows(selected,offer_max)]
    next(r for r in bad if r["verdict"]=="held")["evidence_id"]="EVD-000001"
    try:
        check_claims(bad,selected,offer_max)
    except ValueError:
        return
    raise AssertionError("planted held claim row with an evidence ID passed the ledger check")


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
    if len({p["offer_id"] for p in selected})!=len(selected):
        raise ValueError("duplicate offer ID")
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
    packet_admissions(selected)
    evidence=defaultdict(list)
    proofs=[]
    offers=[]
    bases=[]
    chosen_producers=Counter()
    fknown=set()
    for p in sorted(selected,key=lambda r:r["offer_id"]):
        oid=p["org_id"]
        if oid not in frame_ids:
            raise ValueError("distributor is outside the pinned frame")
        wanted=exact[key(p["producer"])]-{oid}
        producer=next(iter(wanted)) if len(wanted)==1 else ""
        if producer:
            held_pair=oid,producer
            if held_pair in fknown:
                raise ValueError("two quoted producer names resolve to one held pair")
            fknown.add(held_pair)
        day=witness(p,captures,known[oid])
        offer,eid=allocation(p,offer_max,max_id)
        row=dict(evidence_id=eid,record_table="organizations",record_id=oid,claim_type="offers_line_from",
                 claim_detail="offers_line_from; quote: "+p["quote"],source_class="own_site",source_ref=p["source_url"],
                 observed_date=day,tier_effect="supports_U",created_by=LABEL,notes="",address_role="")
        evidence[shards[oid]].append(row)
        url=p["archive_url"]
        archives.append(dict(evidence_id=eid,archive_ref=url.replace("id_/","/",1),captured_at=day,created_by=LABEL))
        proofs.append(dict(evidence_id=eid,record_id=oid,claim_sha256=claim_sha256(row),capture=url,capture_date=day,
                           reader_date=READ_DATE,capture_sha256=p["archive_sha256"],quote_offset=p["quote_offset"],
                           verdict="VERIFIED",reader_family="Gemini 4 Hydrogen"))
        offers.append(dict(offer_id=offer,from_org_id=oid,to_org_id=producer,producer_name_quoted=p["producer"],
                           line_quoted=p["lines"],territory_quoted=p["territory"],evidence_id=eid,observed_date=day,
                           created_by=LABEL,notes=""))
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
                         ("CLAIMS_CHECKED.csv",("table","record_id","field","verdict","evidence_id"),claim_rows(selected,offer_max)),
                         ("BASIS.csv",("table","record_id","field","basis","evidence_id"),bases)):
        files[str((HERE/name).relative_to(ROOT))]=encode(cols,rr)
    files[str((HERE/"INPUTS.sha256").relative_to(ROOT))]=inputs()
    plants(selected[0],captures,known[selected[0]["org_id"]])
    claims_plant(selected,offer_max)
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
    p.add_argument("--packet-only", action="store_true", help="check reader receipts, holds and claims without capture replay")
    args=p.parse_args()
    if args.packet_only:
        if args.apply or args.captures:
            p.error("--packet-only cannot apply data or replay captures")
        selected=decode((HERE/"ADMITTED.csv").read_bytes())[1]
        packet_admissions(selected)
        paths=git("ls-tree", "--name-only", args.base, "data/line_offers.csv")
        previous=decode(git("show", f"{args.base}:data/line_offers.csv"))[1] if paths else []
        offer_max=max((int(row["offer_id"].split("-")[1]) for row in previous),default=0)
        check_claims(decode((HERE/"CLAIMS_CHECKED.csv").read_bytes())[1],selected,offer_max)
        claims_plant(selected,offer_max)
        print(f"{len(selected)} admitted reader receipts, {len(RESERVED_OFFSETS)} dropped offers held. 7/7 reader plants and 1/1 claims plant caught.")
        return
    if args.apply and not args.backups:
        p.error("--apply needs --backups")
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
    print(f"{len(offers)} line-offer pairs. {len(offers)-counts['']} held producer links. {counts['']} quoted-only producer pairs. 16/16 plants caught.")
    print("Offers per distributor",dict(sorted(Counter(r["from_org_id"] for r in offers).items())))


if __name__=="__main__":
    main()
