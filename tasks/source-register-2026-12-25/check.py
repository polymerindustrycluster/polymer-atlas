#!/usr/bin/env python3
"""Check the 2026-12-25 source register rows. Usage: check.py [--bundle DIR]"""
import argparse, collections, csv, hashlib, re, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent; ROOT = HERE.parents[1]
REG = 'source_id,source_name,operator,access_route,access_detail,credential,citation_class,status,last_pull,raw_location,coverage_notes,used_for'.split(',')
SRC = 'source_id,url,terms_url,terms_quote,reuse,file,in_bundle,sha256,bytes,read_date,archive_ref,verdict,used_for'.split(',')
STATUS = ['pulled', 'candidate', 'listed_never_pulled', 'lost_raw', 'tested_and_closed', 'registered_unverified']
bad = []


def need(ok, msg):
    if not ok: bad.append(msg)


def read(path):
    with open(path, newline='', encoding='utf-8') as f:
        r = csv.DictReader(f, strict=True); return r.fieldnames, list(r)


def rendered(r):
    used = re.sub(r'\s*;\s*', ', ', r['used_for'])
    cells = (r['source_name'], r['operator'], f"{r['access_route']} — {r['access_detail']}", r['credential'], r['citation_class'],
             r['last_pull'] or '—', r['raw_location'], used, r['coverage_notes'])
    return '| ' + ' | '.join(c.replace('|', '\\|') for c in cells) + ' |'


ap = argparse.ArgumentParser(); ap.add_argument('--bundle', type=Path); a = ap.parse_args()
cols, reg = read(ROOT / 'docs/sources_registry.csv'); scols, src = read(HERE / 'sources.csv')
need(cols == REG, 'register columns changed'); need(scols == SRC, 'sources.csv columns changed')
ids = [r['source_id'] for r in reg]; need(len(ids) == len(set(ids)), 'a source_id is repeated')
by = {r['source_id']: r for r in reg}; text = (ROOT / 'docs/SOURCES.md').read_text(encoding='utf-8'); lines = text.split('\n')
count = collections.Counter(r['status'] for r in reg)
total = f"**{len(reg)} sources** — " + ', '.join(f'{count[s]} {s}' for s in STATUS) + '.'
need(total in text and sum(count.values()) == sum(count[s] for s in STATUS), 'SOURCES.md totals do not match the register')
mine = sorted({s['source_id'] for s in src}); need(set(mine) <= set(by), 'sources.csv names an unregistered source')
for i in mine:
    r = by.get(i)
    if not r: continue
    need(lines.count(rendered(r)) == 1, f'{i}: SOURCES.md does not show the register row exactly once')
    need(bool(r['last_pull']) == (r['status'] in ('pulled', 'lost_raw')), f'{i}: status and last_pull disagree')
    need(not re.search(r'STORE/raw/\S*2026-12-2[45]', r['raw_location']), f'{i}: claims a store path for these files')
for n, s in enumerate(src, 2):
    need(bool(s['sha256']) == bool(s['bytes']) == bool(s['file']) and re.fullmatch(r'([0-9a-f]{64})?', s['sha256']), f'line {n}: checksum')
    need(s['in_bundle'] == 'no' or by[s['source_id']]['status'] not in ('candidate', 'tested_and_closed'), f'line {n}: bundled file from a source not taken')
    need(s['reuse'] != 'no' or s['in_bundle'] == 'no', f'line {n}: bundled file barred by terms')
own = '\n'.join([p.read_text(encoding='utf-8') for p in (HERE / 'sources.csv', HERE / 'README.md')] + [','.join(by[i].values()) for i in mine if i in by])
need(not re.search(r'[\w.%+-]+@[\w-]+\.[a-z]{2,}', own), 'an email address'); need(not re.search(r'\(\d{3}\) ?\d{3}-\d{4}|\b\d{3}[-.]\d{3}[-.]\d{4}\b', own), 'a phone number')
need(not re.search(r'[?&](u|unid)=|/~[a-z]', own), 'an account URL')
bcols, bat = read(HERE / 'page_batches.csv'); mcols, miss = read(HERE / 'pages_missing.csv')
for b in bat:
    n = {k: int(b[k]) for k in ('pages_wanted', 'found', 'other_copy', 'not_found', 'left_out')}
    need(n['pages_wanted'] == n['found'] + n['other_copy'] + n['not_found'] + n['left_out'], f"{b['batch']}: page counts do not add up")
    need(sum(m['batch'] == b['batch'] and m['source_id'] == b['source_id'] for m in miss) == n['pages_wanted'] - n['found'], f"{b['batch']}: pages_missing.csv is short")
    why = collections.Counter(x['why'].split(':')[0].split(';')[0] for x in miss if x['batch'] == b['batch'] and x['source_id'] == b['source_id'])
    need(why == +collections.Counter({'exact copy not found': n['other_copy'], 'no saved copy found': n['not_found'], 'left out': n['left_out']}), f"{b['batch']}: the reasons in pages_missing.csv do not match the counts")
    m = [x['url'] + x['sha256'] for x in miss if x['batch'] == b['batch'] and x['source_id'] == b['source_id']]; need(len(m) == len(set(m)), f"{b['batch']}: a missing page is listed twice")
    need(b['source_id'] in mine and 'delivery bundle, not yet in STORE/raw' in by[b['source_id']]['raw_location'], f"{b['batch']}: register row does not name the bundle")
files = {s['file']: s['sha256'] for s in src if s['in_bundle'] == 'yes'}
if a.bundle:
    man = dict(reversed(x.split('  ', 1)) for x in (a.bundle / 'MANIFEST.sha256').read_text().splitlines())
    for b in bat:
        d = a.bundle / b['folder']; idx = d / 'index.csv'
        need(hashlib.sha256(idx.read_bytes()).hexdigest() == b['index_sha256'], f"{b['batch']}: index.csv differs")
        rows = {r['file']: r['sha256'] for r in read(idx)[1]}; need(len(rows) == int(b['files']), f"{b['batch']}: file count differs")
        files.update({b['folder'] + k: v for k, v in rows.items()}); files[b['folder'] + 'index.csv'] = b['index_sha256']
    shut = {i for i in by if by[i]['status'] in ('candidate', 'tested_and_closed', 'listed_never_pulled')}
    need(not shut & ({k.split('/')[0] for k in man} | {p.name for p in a.bundle.iterdir() if p.is_dir()}), 'the bundle holds a source that was closed or not taken')
    own_dirs = {f.split('/')[0] for f in files}
    need({k: v for k, v in man.items() if k.split('/')[0] in own_dirs} == files, 'MANIFEST.sha256 differs from the lists here')
    disk = {str(p.relative_to(a.bundle)) for d in own_dirs for p in (a.bundle / d).rglob('*') if p.is_file()}
    need(disk == set(files), 'bundle files differ from the lists here')
    for f in disk & set(files): need(hashlib.sha256((a.bundle / f).read_bytes()).hexdigest() == files[f], f'{f}: checksum differs')
print(f'{len(reg)} register rows, {len(mine)} checked, {len(src)} source rows, {len(files)} files', 'tested in the bundle' if a.bundle else '(bundle not tested)')
print('\n'.join(bad) or 'PASS'); sys.exit(bool(bad))
