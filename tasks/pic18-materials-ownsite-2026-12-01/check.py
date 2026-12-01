#!/usr/bin/env python3
"""Replay the held reads and Wayback proofs, reconstruct the exact data delta and run plants."""
import argparse
from collections import defaultdict
import csv
from difflib import SequenceMatcher
from html.parser import HTMLParser
import importlib.util
import io
import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate
from site_corpus import Corpus, challenged

spec = importlib.util.spec_from_file_location("tm_build", HERE.parent / "pic18-tm-market-ownsite-2026-12-01" / "build.py")
tm = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tm)
git, parse, encode, locate = tm.git, tm.parse, tm.encode, tm.template.locate
LABEL = f"codex {HERE.name}"
DAY = "2026-12-01"
INPUTS = ("SPEC.csv", "CANDIDATES.csv", "HELD.csv", "READS.csv", "NEGATIVES.csv")
CLAIMS = ("table", "record_id", "field", "verdict", "evidence_id")
VOCAB = set(json.loads((ROOT/"docs/schema/vocab.json").read_text())["vocabularies"]["MATERIALS"]["values"])
CONTACT = tm.CONTACT
ACTION = re.compile(r"\b(?:make|makes|made|manufactur\w*|produc\w*|mold\w*|mould\w*|extrud\w*|extrusion|compound\w*|process\w*|run|runs|running|fabricat\w*|formulat\w*|coat\w*|laminat\w*|calender\w*|work(?:s|ing)? with|specializ\w*|use|uses|using|utiliz\w*|convert\w*|mix\w*|recycl\w*|cast\w*)\b", re.I)
TITLE = re.compile(r"(?:^|[\s_-])(?:heading|title|menu|navbar|breadcrumb)(?:$|[\s_-])", re.I)
BLOCK = set("p li dd dt td th div section article blockquote pre ul ol table h1 h2 h3 h4 h5 h6 nav".split())
SKIP = set("script style template noscript nav button select h1 h2 h3 h4 h5 h6".split())
VOID = set("img br hr meta link input area base col embed param source track wbr".split())


def read(path):
    return tm.read_csv(path)


def write(path, rows, fields):
    with path.open("w", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fields, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def sha(raw):
    return tm.hashlib.sha256(raw).hexdigest()


class BodyBlocks(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.stack, self.pending, self.blocks = [], [], []
        self.feed(raw.decode("utf-8"))
        self.close()
        self.flush()

    def flush(self):
        if self.pending:
            self.blocks.append(gate.norm_space(" ".join(self.pending)))
            self.pending.clear()

    def handle_starttag(self, tag, pairs):
        attrs = dict(pairs)
        forbidden = (tag in SKIP or attrs.get("aria-hidden") == "true"
                     or attrs.get("role") in {"heading","menu","menuitem","navigation"}
                     or TITLE.search((attrs.get("class") or "")+" "+(attrs.get("id") or "")))
        if forbidden or tag in BLOCK:
            self.flush()
        if tag not in VOID:
            self.stack.append((tag,bool(forbidden)))

    def handle_endtag(self, tag):
        for at in range(len(self.stack)-1,-1,-1):
            if self.stack[at][0] == tag:
                if self.stack[at][1] or tag in BLOCK:
                    self.flush()
                del self.stack[at:]
                break

    def handle_data(self, data):
        if not any(forbidden for _,forbidden in self.stack):
            self.pending.append(data)


def sentence(raw, quote, phrase):
    needle = re.compile(r"(?<!\w)"+re.escape(phrase)+r"(?!\w)", re.I)
    for block in BodyBlocks(raw).blocks:
        if not needle.search(block):
            continue
        for ab in re.split(r"(?<=[.!?])\s+",block):
            for match in SequenceMatcher(None,quote,ab,autojunk=False).get_matching_blocks():
                text=ab[match.b:match.b+match.size].strip()
                if len(text)>=20 and needle.search(text) and ACTION.search(ab):
                    return text
    return ""


def replay_item(r, raw, website, archive=False):
    if r["value"] not in VOCAB:
        raise ValueError("outside MATERIALS")
    if not gate.own_domain(gate.host_path(r["url"],preserve_path=True),gate.host_path(website,preserve_path=True)):
        raise ValueError("page is outside the owner's domain")
    if archive:
        m = gate.ARCHIVE_RE.fullmatch(r["capture"])
        if not m or not m[2] or not gate.same_page(m[3],r["url"]):
            raise ValueError("archive must capture the cited page")
        date = f"{m[1][:4]}-{m[1][4:6]}-{m[1][6:8]}"
        if date != r["capture_date"] or not "2024-12-01" <= date <= DAY:
            raise ValueError("archive date outside the accepted window")
    q, off = r["quote"], int(r["quote_offset"])
    if sha(raw) != r["capture_sha256"] or off < 0 or len(q) < 20 or CONTACT.search(q) or "█" in q:
        raise ValueError("quote does not replay safely")
    if gate.capture_text(raw)[off:off+len(q)] != q:
        raise ValueError("quote does not replay safely")
    if archive and (not r["material_phrase"] or not sentence(raw,q,r["material_phrase"])):
        raise ValueError("material appears only in a heading, tile or menu, or the body lacks a statement")


def verify_pair(c, reads, website, original, archived):
    if len(reads)!=2 or {gate.family_of_text(r["reader_family"]) for r in reads}!={"google","openai"}:
        raise ValueError("pair must have both independent readers")
    for r in reads:
        if tm.key(r)!=tm.key(c) or r["reader_date"]!=DAY or r["verdict"]!="STATED":
            raise ValueError("bad measured pair")
        replay_item(r,original(r),website)
    independent=next(r for r in reads if gate.family_of_text(r["reader_family"])=="google")
    if (independent["quote"],independent["url"]) != (c["quote"],c["url"]):
        raise ValueError("published quote differs from the independent family's reading")
    replay_item(c,archived(c),website,archive=True)
    return independent



def fetch_archives(rows, folder, request=None):
    """Fetch each pinned Wayback id_ URL once and pin the decoded body before replay."""
    pinned = {}
    for r in rows:
        url, digest = r["capture"], r["capture_sha256"]
        m = gate.ARCHIVE_RE.fullmatch(url)
        if not m or not m[2] or not re.fullmatch(r"[a-f0-9]{64}", digest):
            raise ValueError("expected a pinned Wayback id_ URL and SHA-256")
        if url in pinned and pinned[url] != digest:
            raise ValueError("conflicting SHA-256 digests for one pinned Wayback URL")
        pinned[url] = digest
    if request is None:
        request = Corpus(folder / "transport").request  # AtlasSiteCorpus user agent, per-host pacing.
    for url, digest in sorted(pinned.items()):
        response = request(url, 1)
        if response["exit"] or response["code"] != 200:
            raise ValueError(f"Wayback fetch failed with HTTP {response['code']}, curl exit {response['exit']}")
        raw = gate.decode_capture(response["raw"], "")
        if challenged(response["code"], raw.decode("utf-8", "replace")):
            raise ValueError("Wayback fetch returned a challenge")
        if sha(raw) != digest:
            raise ValueError("fetched Wayback SHA-256 mismatch")
        (folder / f"{digest}.html").write_bytes(raw)
    return len(pinned)


def fetched_hash_plant():
    program = """
import gzip
from pathlib import Path
import sys
import tempfile
sys.path.insert(0, sys.argv[1])
from check import fetch_archives
with tempfile.TemporaryDirectory() as folder:
    row = {"capture": "https://web.archive.org/web/20261201120000id_/https://example.org/",
           "capture_sha256": "0" * 64}
    response = {"code": 200, "exit": 0, "raw": gzip.compress(b"<p>Archive body</p>")}
    fetch_archives([row], Path(folder), lambda url, delay: response)
"""
    child = subprocess.run([sys.executable, "-I", "-c", program, str(HERE)], capture_output=True, text=True)
    assert child.returncode != 0 and "fetched Wayback SHA-256 mismatch" in child.stderr
    print(f"Plant caught: fetched archive SHA-256 mismatch (exit {child.returncode})")

def plants():
    site="https://example.org/"
    cap="https://web.archive.org/web/20261201120000id_/"+site
    body=b"<main><p>We mold polypropylene at this facility every week.</p></main>"
    quote=gate.capture_text(body)
    c=dict(owner="PLANT",value="polypropylene_pp",url=site,capture=cap,capture_date=DAY,
           capture_sha256=sha(body),quote_offset="0",quote=quote,material_phrase="polypropylene")
    readers=[dict(c,reader_family=f,reader_date=DAY,verdict="STATED") for f in ("Gemini (Google)","Codex (OpenAI)")]
    verify_pair(c,readers,site,lambda _:body,lambda _:body)
    titled=b"<main><h2>Polypropylene</h2><p>We mold materials at this facility.</p></main>"
    tests=(
        ("non-replaying quote","quote does not replay",lambda:replay_item(dict(c,quote="Invented words that do not occur here."),body,site,True)),
        ("one reader","both independent readers",lambda:verify_pair(c,readers[:1],site,lambda _:body,lambda _:body)),
        ("out-of-vocabulary token","outside MATERIALS",lambda:replay_item(dict(c,value="invented_polymer"),body,site,True)),
        ("wrong-domain page","outside the owner's domain",lambda:replay_item(dict(c,url="https://other.example/"),body,site,True)),
        ("heading-only material","only in a heading",lambda:replay_item(
            dict(c,capture_sha256=sha(titled),quote=gate.capture_text(titled)),titled,site,True)),
    )
    for name,expected,run in tests:
        try:
            run()
        except ValueError as exc:
            assert expected in str(exc),name
        else:
            raise AssertionError(f"missed plant: {name}")
        print(f"Plant caught: {name}")
    fetched_hash_plant()
    total = len(tests) + 1
    print(f"Planted defects: {total}/{total} caught")


def plan(base, original, archived):
    specs,candidates,held,reads=(read(HERE/(name+".csv")) for name in ("SPEC","CANDIDATES","HELD","READS"))
    expected,yes,no=(set(map(tm.key,rr)) for rr in (specs,candidates,held))
    assert len(expected)==len(specs)==44 and len(yes)==len(candidates) and len(no)==len(held)
    assert yes|no==expected and not yes&no and all(r["reason"] for r in held)
    by_read=defaultdict(list)
    for r in reads:
        by_read[tm.key(r)].append(r)
    assert set(by_read)==yes
    orgs={o:locate(base,o) for o,_ in yes}
    data,locations,values,notes={},defaultdict(list),defaultdict(dict),defaultdict(dict)
    evidence,archives,proofs,claims=[],[],[],[]
    if candidates:
        greatest=max(int(e["evidence_id"].split("-")[1])
                     for a in git("ls-tree","--name-only",base,"data/").decode().splitlines()
                     if a.startswith("data/evidence_")
                     for e in csv.DictReader(io.StringIO(git("show",f"{base}:{a}").decode(), newline="")))
    for i,c in enumerate(sorted(candidates,key=tm.key),1):
        o,v=tm.key(c)
        path,org=orgs[o]
        assert not org["materials"].strip(),f"owner no longer has a blank field: {o}"
        r=verify_pair(c,by_read[o,v],org["website"],original,archived)
        eid=f"EVD-{greatest+i:06d}"
        values[path].setdefault(o,[]).append(v)
        if v=="other_specified_in_notes":
            notes[path][o]=c["material_phrase"]
        ev=dict(evidence_id=eid,record_table="organizations",record_id=o,claim_type="scope",
                claim_detail=f"Materials: {v} (Wayback capture); quote: {c['quote']}",source_class="own_site",
                source_ref=c["url"],observed_date=DAY,tier_effect=f"supports_{org['verification_tier']}",
                created_by=LABEL,notes="",address_role="")
        locations[path.replace("/organizations_","/evidence_organizations_")].append(ev)
        evidence.append(ev)
        archives.append(dict(evidence_id=eid,archive_ref=re.sub(r"(\d{14})id_/",r"\1/",c["capture"]),
                             captured_at=c["capture_date"],created_by=LABEL))
        proofs.append(dict(evidence_id=eid,record_id=o,claim_sha256=gate.claim_sha256(ev),capture=c["capture"],
                           capture_date=c["capture_date"],capture_sha256=c["capture_sha256"],
                           quote_offset=c["quote_offset"],verdict="VERIFIED",
                           reader_family=r["reader_family"],reader_date=DAY))
        claims.append(dict(table="organizations",record_id=o,field="materials",verdict="corrected",evidence_id=eid))
    for path, changes in values.items():
        header,rows,ending=parse(git("show",f"{base}:{path}"))
        for r in rows:
            o=r["org_id"]
            if o in changes:
                r["materials"]=";".join(sorted(changes[o]))
                if o in notes[path]:
                    r["materials_other_note"]=notes[path][o]
        data[path]=encode(rows,header,ending)
    for path,rr in locations.items():
        data[path]=tm.append_csv(base,path,rr)
    if archives:
        data["data/archive_links.csv"]=tm.append_csv(base,"data/archive_links.csv",archives)
    return data,proofs,claims,len(orgs)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base",required=True)
    parser.add_argument("--held-root",type=Path)
    source=parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--captures",type=Path)
    source.add_argument("--fetch",action="store_true")
    parser.add_argument("--apply",action="store_true")
    parser.add_argument("--binding-gate",action="store_true")
    args=parser.parse_args()
    if args.fetch:
        with tempfile.TemporaryDirectory(prefix="materials-wayback-replay-") as folder:
            captures=Path(folder)
            count=fetch_archives(read(HERE / "BINDING_PROOF.csv"), captures)
            print(f"Fetched and verified {count} pinned Wayback id_ copies")
            replay(args, captures)
    else:
        replay(args, args.captures)


def replay(args, captures):
    original=lambda row:(args.held_root/row["held_capture_path"]).read_bytes()
    archived=lambda row:tm.template.pinned(row["capture_sha256"],captures)
    data,proofs,claims,n=plan(args.base,original,archived)
    manifest="".join(f"{sha((HERE/name).read_bytes())}  {(HERE/name).relative_to(ROOT)}\n" for name in INPUTS)
    proof_path,claim_path=HERE/"BINDING_PROOF.csv",HERE/"CLAIMS_CHECKED.csv"
    if args.apply:
        for path,contents in data.items():
            (ROOT/path).write_bytes(contents)
        write(proof_path,proofs,("evidence_id","record_id","claim_sha256","capture","capture_date","capture_sha256",
                                 "quote_offset","verdict","reader_family","reader_date"))
        write(claim_path,claims,CLAIMS)
        (HERE/"INPUTS.sha256").write_text(manifest)
    assert set(git("diff","--name-only",args.base,"--","data/").decode().splitlines())==set(data)
    assert all((ROOT/path).read_bytes()==body for path,body in data.items())
    assert read(proof_path)==proofs and read(claim_path)==claims and (HERE/"INPUTS.sha256").read_text()==manifest
    print(f"Clean replay: {len(proofs)} added owner-material pairs across {n} organizations")
    plants()
    if args.binding_gate:
        head=git("rev-parse","HEAD").decode().strip()
        assert not git("status","--porcelain","--","data/",str(HERE.relative_to(ROOT)))
        pinned={r["capture"]:r for r in proofs}
        gate.fetch_url=lambda url:archived(pinned[url])
        merge=git("commit-tree",f"{head}^{{tree}}","-p",args.base,"-p",head,"-m","Local materials binding replay").decode().strip()
        rc=gate.main(["--new-since",args.base,"--head",merge,"--pr-head",head])
        if rc:
            sys.exit(rc)


if __name__=="__main__":
    main()
