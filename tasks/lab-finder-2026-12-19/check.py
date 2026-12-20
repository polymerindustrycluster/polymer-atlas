#!/usr/bin/env python3
"""Replay the December 19 lab additions from the source store and compare SQLite."""
import argparse
import csv
import hashlib
import html
import io
import json
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
from urllib.parse import urljoin

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import build_site
import lab_finder
from check_evidence_binding import capture_text

BASE = '12cb960fcf2e558916fac868b7baa451e493516a'
PACKET = '35a5420736a4675a13ae059c5f61e2f8fd1ce844aa12f8425c5f5df946e5dddd'
# Reviewed whole-table snapshots, including names and restrictions.
TABLES = {
    'test_methods': (412, 'f245c50b80c385f34a163f0542bb2848fb32e10008ecd6cf8a0940fc4408cfc1'),
    'lab_test_offerings': (121, '159919a0fe54304f52c8995c5c2f33c9d4d941608df36272f161a6eaaa207999'),
    'lab_accreditations': (14, '182b8643acaec94b0ab86e518541ec5b9e69dc42a98962701470b8da06f42e71'),
    'accreditation_scope_methods': (542, 'be430ec7d31bcb3bb6bc46e3f33cdab02faa2e606a67f2ce4cd65c77b96f5b4a'),
}


def require(ok, label):
    if not ok:
        raise ValueError(label)


def pinned(data, digest, label):
    require(hashlib.sha256(data).hexdigest() == digest, label)
    return data


def pdf(data, *args):
    raw = subprocess.check_output(['pdftotext', '-layout', *args, '-', '-'], input=data)
    return {n: ' '.join(p.split()) for n, p in enumerate(raw.decode().split('\f'), 1) if p.strip()}


EQUIPMENT = '1bed6b89be6fc65da32183940f63151ec9921b2eded3a244c22cd8095173dfa3'

CHEMS = {'LTO-000049', 'LTO-000050', 'LTO-000051'}


def check_chems(service, form, url):
    require(url == 'https://www.chemsultants.com/contact' and
            re.search(fr'<a [^>]*href="{re.escape(url)}"[^>]*><span [^>]+>CONTACT US</span></a>',
                      service.decode()), 'Chemsultants service link')
    require('Contact Us / Request Quote' in capture_text(form) and
            b'data-hook="form-field-select_a_service"' in form, 'Chemsultants quote form')
    options = re.search(rb'"view":\{"label":"Select a Service","options":(\[.*?\]),"fieldType":"DROPDOWN"', form)
    require(options and any(o.get('label') == o.get('value') == 'Lab Services'
                            for o in json.loads(options[1])), 'Chemsultants Lab Services option')


def rate_table(page):
    table, = re.findall(r'<table\b[^>]*>(.*?)</table>', page, re.S)
    rows = []
    for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>', table, re.S):
        cells = re.findall(r'<t[hd]\b[^>]*>(.*?)</t[hd]>', tr, re.S)
        rows.append([' '.join(html.unescape(re.sub('<[^>]*>', ' ', c)).split()) for c in cells])
    return rows


def scsam_rates(body):
    page = body.decode()
    text = ' '.join(html.unescape(re.sub('<[^>]*>', ' ', page)).split())
    require('Swagelok Center for Surface Analysis of Materials' in text and
            'New external academic, non-profit, or industry labs must sign the SCSAM Service Agreement' in text,
            'SCSAM outside access')
    rows = rate_table(page)
    require(rows[:2] == [['', 'Internal (CWRU)', 'External (Non-profit/Academic)', 'Industry'],
                         ['Instrument', '$/hr', '$/hr', '$/hr']], 'SCSAM industry header')
    return [' '.join(row) for row in rows[2:] if len(row) == 4 and row[0] and re.fullmatch(r'(?:[1-9][0-9]*|\$[1-9][0-9]*/hour)', row[-1])]


def kent_services(body, staff):
    """Only the industry columns apply. Staff service is explicit on the linked facility page."""
    require(b'href="/amlci/rates"' in staff and
            'industry are welcome to get their research project done with professional quality '
            'by themselves or by the AMLCI research staff.' in capture_text(staff), 'Kent staff work')
    text = capture_text(body)
    require('Hourly rates at AMLCI Characterization Facility' in text and
            'Rates for training and staff operation are normally the sum of the two parts' in text and
            'The users need to purchase their own tips' in text, 'Kent terms')
    rows = [r for r in rate_table(body.decode()) if any(r)]
    require(len(rows) == 18 and rows[:2] == [
        ['Instrument', 'Basic Characterization Service', 'Extra Staff Involvement'],
        ['Academic (KSU /outside)', 'Industry / IPP'] * 2], 'Kent columns')
    names = [name for name, _, base, _, extra in rows[2:]
             if re.fullmatch('[1-9][0-9]*/[1-9][0-9]*', base) and re.fullmatch('[1-9][0-9]*', extra)]
    require(len(names) == len(set(names)) == 16, 'Kent rates')
    return names


def case_services(body):
    """Read the pinned table. The usual page extractor stops at the breadcrumb."""
    page = body.decode()
    require('Soft Matter Characterization Laboratory is hosted by the Department of '
            'Macromolecular Science and Engineering at Case Western Reserve University.' in page,
            'Case Western host')
    rows = rate_table(page)
    require(rows[:2] == [['', '', 'Price per hour'],
                         ['Instrument', 'Offering', 'Internal', 'External Academic/Non-profit',
                          'External Industry']] and len(rows) == 34, 'Case Western columns')
    full = [name for name, kind, _, _, industry in rows[2:]
            if kind == 'Full service' and re.fullmatch(r'\$[1-9][0-9]*', industry)]
    require(len(full) == len(set(full)) == 8, 'Case Western industry rates')
    return full


def check_westlake(pages, records):
    require('3 Northern weathering exposures done at the Q-Lab facility located at '
            '800 Canterbury Road, Westlake, OH 44145' in pages[13], 'Westlake footnote')
    selected = [r for r in records.values() if r['source'] == 'ohio']
    require(len(selected) == 6, 'Westlake selection')
    for r in selected:
        page, title = r['page'], r['anchors'][0]
        require(page in (6, 8) and re.match(r'^(ASTM|SAE) [A-Z][0-9]+ 3 ', title)
                and pages[page].count(title) == 1, 'Westlake method marker')


def verify_directory(packet, raw):
    """Match the commercial code in its own certificate block, never a sibling."""
    with (ROOT / 'data/lab_accreditations.csv').open() as f:
        rows = list(csv.DictReader(f))
    proofs = packet['commercial']
    require(len(proofs) == 12 and set(proofs) == {r['accreditation_id'] for r in rows if r['commercial_code']},
            'commercial coverage')
    labels = {'C1': 'Commercially Available', 'C2': 'Limited Commercially Availability',
              'C3': 'Not Commercially Available'}
    for row in rows:
        if not row['commercial_code']:
            require(not row['commercial_source'] and not row['commercial_observed_date'], 'orphan commercial field')
            continue
        proof = proofs[row['accreditation_id']]
        key = proof['doc']
        doc = packet['documents'][key]
        code = proof['code']
        require((row['site_id'], row['certificate_number'], row['commercial_code'], row['commercial_source'],
                 row['commercial_observed_date']) ==
                (proof['site'], proof['number'], code, doc['url'], doc['retrieved'][:10]), 'directory binding')
        text = raw[key].decode('utf-8')
        def plain(s):
            return ' '.join(html.unescape(re.sub('<[^>]*>', ' ', s)).split())
        names = re.findall(r'font-weight:bold;">([^<]*)</p>', text)
        addresses = re.findall(r'fa-map-marker"></span>(.*?)</a>', text, re.S)
        require(proof['operator'] in map(plain, names) and list(map(plain, addresses)) == [proof['address']],
                key + ' directory premises')
        blocks = [plain(x) for x in text.split('<h4><strong>')[1:] if x.startswith(proof['number'].lstrip('0') + ':')]
        require(len(blocks) == 1, key + ' directory certificate')
        block = blocks[0]
        expiry = '-'.join(row['valid_to'].split('-')[1:] + [row['valid_to'][:4]]).replace('-', '/')
        require(block.count('Commercial Code:') == 1 and
                'Commercial Code: ' + labels[code] + ' (' + code + ')' in block and
                'Expiration Date: ' + expiry in block and row['standard'] in block, key + ' commercial code')


def read_sources(packet, store):
    docs = packet['documents']
    lines = sorted(f"{d['sha256']}  {d['path']}" for d in docs.values())
    require(len(set(lines)) == 68 and (HERE / 'INPUTS.sha256').read_text().splitlines() == lines, 'manifest')
    raw, pages = {}, {}
    for key, doc in docs.items():
        body = pinned((store / doc['path']).read_bytes(), doc['sha256'], key)
        raw[key] = body
        pages[key] = pdf(body) if doc['path'].endswith('.pdf') else {0: capture_text(body)}
    verify_directory(packet, raw)
    # Check the actual certificate text independently of the download hash.
    key = packet['commercial']['LAC-000001']['doc']
    altered = raw[key].replace(b'(C1)', b'(C3)')
    require(altered != raw[key], 'missing directory control')
    try:
        verify_directory(packet, {**raw, key: altered})
    except ValueError as error:
        require(str(error) == key + ' commercial code', 'unexpected directory failure')
    else:
        raise ValueError('incorrect commercial code accepted')
    pages['kent'] = {0: kent_services(raw['kent'], raw['staff'])}
    selection = [a for r in packet['records'].values() if r['source'] == 'kent' for a in r['anchors']]
    require(len(selection) == len(set(selection)) == 10, 'Kent selection')
    section = pages['nsl'][0].split('Our physical testing and mechanical analysis capabilities include:', 1)[1]
    section, boundary, _ = section.partition('Polymer Lab Instrumentation')
    names = [r['anchors'][0] for r in packet['records'].values()
             if r['source'] == 'nsl' and 'Our physical testing and mechanical analysis capabilities include'
             in r['anchors']]
    require(boundary and len(names) == len(set(names)) == 20 and all(name in section for name in names),
            'NSL physical testing')
    pages['scsam'] = {0: scsam_rates(raw['scsam'])}
    try:
        scsam_rates(raw['scsam'].replace(b'Industry', b'Internal'))
    except ValueError as error:
        require(str(error) == 'SCSAM industry header', 'unexpected SCSAM failure')
    else:
        raise ValueError('missing industry column accepted')
    hourly = next(p['passage'] for p in packet['instruments'].values()
                  if p['source'] == 'scsam' and p['passage'].startswith('Bruker Tracer '))
    require(hourly in pages['scsam'][0], 'portable XRF hourly row')
    altered = raw['scsam'].replace(b'$105/hour', b'$105/day')
    require(altered != raw['scsam'] and all('Bruker Tracer' not in line for line in scsam_rates(altered)),
            'XRF day rate mistaken for hourly industry listing')
    instruments = case_services(raw['case'])
    expected = [name for r in packet['records'].values() if r['source'] == 'case' for name in r['anchors']]
    require(instruments == expected, 'Case Western full-service instruments')
    pages['case'] = {0: instruments}
    # A2LA 0859.01 covers more than one location. Only selected Q-RACK rows
    # with a superscript 3 refer to northern exposure in Westlake.
    require(b'href="/sites/default/files/Accreditation/ISO17025_A2LA-Q-Lab_Florida_Testing.pdf"' in raw['qcred']
            and 'Q-Lab Florida and Ohio Testing 0859.01' in pages['qcred'][0], 'Q-Lab scope link')
    check_westlake(pages['ohio'], packet['records'])
    for phrase in ('CASE WESTERN RESERVE UNIVERSITY SDLE CENTER INDUSTRIAL RATES',
                   'INDOOR SOLAR EXPOSURE EQUIPMENT Hourly Daily',
                   'INDOOR ENVIRONMENTAL EXPOSURE EQUIPMENT Hourly Daily',
                   'ALL EXPOSURES ARE SUBJECT TO A ONE-TIME $100 SETUP FEE'):
        require(phrase in pages['sdle'][1], 'SDLE rate basis')
    require('Center for Scientific Excellence (CSE) at Walsh University' in pages['walsh'][0]
            and 'fee-for-services analytical laboratory' in pages['walsh'][0], 'Walsh access')
    require('PolyInsight has capabilities' in pages['polyinsight'][0], 'PolyInsight equipment')
    for eid, proof in packet['instruments'].items():
        doc = proof['source']
        require(proof['passage'].strip() and
                pages[doc][1 if doc == 'sdle' else 0].count(proof['passage']) == 1, eid + ' instrument')
    check_chems(raw['chems'], raw['chems-form'], docs['chems-form']['url'])
    for key, proof in packet['quote_invitations'].items():
        require(proof['text'] in pages[key][0], key + ' quote invitation')
        body = raw[key].decode()
        link = re.escape(proof['link'])
        label = re.escape(proof['label'])
        require(re.search(fr'<a\s[^>]*?href="{link}"[^>]*>\s*{label}\s*<', body), key + ' quote link')
        if 'site' in proof:
            require(proof['lab'] in pages[key][0], key + ' lab location')
            address = f"{proof['street']}.<br />{proof['city']}, {proof['state']} {proof['zip']}, USA"
            require(address in body, key + ' business address')
    for key, index in [('hud', 'alt-index'), ('ats', 'alt-index'), ('ics', 'ics-index'), ('ace', 'ace-index')]:
        hrefs = re.findall(r'''href=["']([^"']+)["']''', raw[index].decode(), re.I)
        require(any(urljoin(docs[index]['url'], s) == docs[key]['url'] for s in hrefs), key + ' link')
    require(b'ALTTRAN Technical Services provides professional rubber testing services' in raw['alt-index'], 'ATS')
    for side, x in [('left', '0'), ('right', '396')]:
        pages[side] = pdf(raw['ats'], '-x', x, '-y', '0', '-W', '396', '-H', '612')
    def packaging(text):
        selected = [e for e in packet['records'].values() if e['source'] == 'flex']
        require(len(selected) == 5, 'packaging inventory')
        for entry in selected:
            intro, quote, heading, test = entry['anchors']
            require(all(text.count(x) == 1 for x in (intro, quote, heading, test, 'Physical Testing Services:'))
                    and text.index(intro) < text.index(quote) < text.index(heading) < text.index(test)
                    < text.index('Physical Testing Services:'), 'packaging passage')
    packaging(pages['flex'][0])
    for word in ('DSC Testing', 'Call today for a quote today!'):
        try:
            packaging(pages['flex'][0].replace(word, ''))
        except ValueError:
            continue
        raise ValueError('missing packaging passage accepted')
    for key, evidence in packet['records'].items():
        doc, pg = evidence['source'], evidence['page']
        for i, quote in enumerate(evidence['anchors']):
            src = evidence.get('column', doc) if i else doc
            require(quote and quote in pages[src][pg], key + ' passage')
        for extra, quotes in evidence.get('also', {}).items():
            require(all(q in pages[extra][0] for q in quotes), key + ' supporting text')
        if doc.startswith('d'):
            require(docs[doc]['url'].encode() in raw['aro'] and
                    'ASTM ' + doc.upper() + ' - From $' in pages['aro'][0], key + ' pricing')
    require('Salt Spray (fog)1 Ambient to 90 °C ISO 7253 ISO 9227' in pages['auto2'][4],
            'Strongsville salt spray continuation')
    require('ISO 9227 JASO M610 JIS H8502 Sect. 7.1 JIS Z2371' in pages['auto2'][4]
            and 'Delphi DX551300 Sect 4.3, 4.3.2 DIN 50021' in pages['auto2'][3],
            'Strongsville JIS and DIN salt fog')
    for doc, scope in packet['scopes'].items():
        require(all(q in pages[doc][scope['page']] for q in scope['anchors']), doc + ' certificate')


def compare(con):
    rows, added = {}, set()
    for name, (n, sha) in TABLES.items():
        path = 'data/' + name + '.csv'
        data = pinned((ROOT / path).read_bytes(), sha, path)
        base = subprocess.check_output(['git', 'show', BASE + ':' + path], cwd=ROOT)
        if name not in ('lab_test_offerings', 'lab_accreditations'):
            require(data.startswith(base), name + ' prior bytes')
        reader = csv.reader(io.StringIO(data.decode()))
        fields = next(reader)
        require(fields == lab_finder.FIELDS[name], name + ' columns')
        csv_rows = sorted(tuple(r) for r in reader)
        sql_rows = sorted(tuple('' if x is None else str(x) for x in r)
                          for r in con.execute('SELECT * FROM ' + name))
        require(csv_rows == sql_rows, name + ' SQLite')
        before = list(csv.reader(io.StringIO(base.decode())))[1:]
        require(len(csv_rows) == len(before) + n, name + ' count')
        head, prefix = lab_finder.KEY[name]
        start = max(int(r[0][4:]) for r in before)
        ids = {f'{prefix}-{x:06d}' for x in range(start + 1, start + n + 1)}
        table = {r[0]: dict(zip(fields, r, strict=True)) for r in csv_rows}
        require(len(table) == len(csv_rows) and ids <= table.keys(), name + ' identifiers')
        if name == 'lab_test_offerings':
            for old in csv.DictReader(io.StringIO(base.decode())):
                if 1 <= int(old['offering_id'][4:]) <= 8:
                    require(old['access_mode'] == 'not_stated', 'prior access')
                    old['access_mode'] = 'fee_for_service'
                old['request_url'] = table[old['offering_id']]['request_url']  # checked against the page below
                require(table[old['offering_id']] == old, 'changed prior offer')
        if name == 'lab_accreditations':
            for old in csv.DictReader(io.StringIO(base.decode())):
                current = table[old['accreditation_id']]
                require(old == {k: current[k] for k in old}, 'changed prior certificate')
        added.update(ids)
        rows.update(table)
    return rows, added


def scope_limits(con):
    for cert, count, material in (
            ('LAC-000009', 16, 'Plastics'),
            ('LAC-000011', 27, 'Fiber-reinforced thermoset composites')):
        values = con.execute('SELECT material FROM accreditation_scope_methods '
                             'WHERE accreditation_id=?', (cert,)).fetchall()
        require(values == [(material,)] * count, cert + ' material')
    prop = con.execute('SELECT standard_code, name FROM accreditation_scope_methods '
                       'JOIN test_methods USING(method_id) WHERE scope_method_id=?', ('LSM-000230',)).fetchall()
    require(prop == [('ASTM D7984', 'Thermal effusivity')], 'ACE scope property')


def verify(packet, con):
    records = packet['records']
    scope_limits(con)
    rows, added = compare(con)
    require(records.keys() == {k for k in added if k.startswith(('LTO-', 'LSM-'))}, 'claim inventory')
    sites = {r[0]: list(r[1:]) for r in con.execute(
        'select site_id,org_id,street_address,city,state,zip from sites')}
    web = dict(con.execute('select org_id,website from organizations union all select org_id,website from ecosystem'))
    docs = packet['documents']
    for doc, s in packet['scopes'].items():
        a = rows[s['id']]
        require(a['site_id'] == s['site'] and sites[s['site']] == s['operator_and_location']
                and a['source_ref'] == docs[doc]['url'] and a['certificate_number'] in s['anchors']
                and a['standard'] in s['anchors'], doc + ' premises or certificate')
    # These sites have no structured street. Require the independently held locator.
    require(con.execute("SELECT count(*) FROM sites WHERE site_id='SITE-000483' "
                        "AND site_name='Molded Fiber Glass Research Company' AND county='Ashtabula' "
                        "AND notes LIKE '%Cert. 1280.01%1315 West 47th Street%'").fetchone()[0] == 1,
            'Ashtabula lab and certificate')
    require(con.execute("SELECT count(*) FROM evidence WHERE evidence_id='EVD-424305' "
                        "AND record_id='SITE-000212' AND claim_type='address' AND source_class='own_site' "
                        "AND claim_detail LIKE '%HEXPOL Burton 14330 Kinsman Road, Burton, OH, 44021,%'").fetchone()[0] == 1,
            'Burton street witness')
    # Equipment describes the instrument and its access, never an accredited method.
    equipment = pinned((ROOT / 'data/equipment.csv').read_bytes(), EQUIPMENT, 'equipment.csv')
    reader = csv.DictReader(io.StringIO(equipment.decode()))
    instruments = {r['equipment_id']: r for r in reader}
    prior = subprocess.check_output(['git', 'show', BASE + ':data/equipment.csv'], cwd=ROOT)
    require(equipment.startswith(prior), 'prior equipment')
    before = {r['equipment_id'] for r in csv.DictReader(io.StringIO(prior.decode()))}
    require(instruments.keys() - before == packet['instruments'].keys()
            and len(packet['instruments']) == 28, 'equipment inventory')
    actual = [tuple('' if x is None else str(x) for x in row)
              for row in con.execute('SELECT ' + ','.join(reader.fieldnames) + ' FROM equipment')]
    require(sorted(actual) == sorted(tuple(r.values()) for r in instruments.values()), 'equipment SQLite')
    programs = dict(con.execute('SELECT program_id,institution_org_id FROM programs'))
    for eid, proof in packet['instruments'].items():
        doc = proof['source']
        owner, program, domain = {
            'npic': ('ORG-000501', 'PROG-000022', 'www.uakron.edu'),
            'kent': ('ORG-000503', 'PROG-000014', 'www.kent.edu'),
            'scsam': ('ORG-000502', '', 'engineering.case.edu'),
            'sdle': ('ORG-000502', 'PROG-000012', 'engineering.case.edu'),
            'walsh': ('ORG-001318', 'PROG-000026', 'www.walsh.edu'),
            'polyinsight': ('ORG-000507', '', 'polyinsight.com'),
        }[doc]
        item = instruments[eid]
        require(item['host_org_id'] == owner and item['program_id'] == program
                and not item['site_id'] and (not program or programs[program] == owner)
                and item['access_mode'] == ('not_stated' if doc in ('polyinsight', 'npic') else 'fee_for_service')
                and item['source_ref'] == docs[doc]['url']
                and item['source_ref'].startswith('https://' + domain + '/')
                and all(w in proof['passage'] for w in item['name'].split()), eid + ' equipment binding')
    quoted = set()
    for doc, proof in packet['quote_invitations'].items():
        site = proof.get('site', '')
        if site:
            require(sites[site] == [proof[k] for k in ('org', 'street', 'city', 'state', 'zip')], doc + ' site')
        for oid in proof['offers']:
            r = rows[oid]
            require(oid not in quoted and r['host_org_id'] == proof['org'] and r['site_id'] == site
                    and r['source_ref'] == docs[doc]['url'] and r['access_mode'] == 'fee_for_service'
                    and r['request_url'] == proof['link'] and lab_finder.own_page(proof['link'], web[proof['org']]), oid + ' access')
            quoted.add(oid)
    # The two-page exception verifies a destination only. It confers no access or location.
    for oid in CHEMS:
        r = rows[oid]
        require(r['host_org_id'] == 'ORG-000274' and r['source_ref'] == docs['chems']['url']
                and r['request_url'] == docs['chems-form']['url'] and not r['site_id']
                and r['access_mode'] == 'not_stated', oid + ' two-page proof')
    require(len(quoted) == 58 and quoted | CHEMS == {k for k, r in rows.items() if r.get('request_url')},
            'quote inventory')
    used, scopes = set(), set()
    for key, proof in records.items():
        r = rows[key]
        doc = proof['source']
        m = rows[proof['method']]
        require(m['method_id'] == r['method_id'], key + ' method')
        code = m['standard_code']
        url = docs[doc]['url']
        if code:
            token = re.sub('[ -]', '', code.removeprefix('ASTM '))
            rx = r'(?<![A-Za-z0-9])' + r'[ -]*'.join(token) + r'(?![A-Za-z0-9]|[-.]\d)'
            require(re.search(rx, ' '.join(proof['anchors']), re.I), key + ' standard')
        if m['source_ref'] == url:
            used.add(m['method_id'])
        if key.startswith('LSM'):
            a = rows[r['accreditation_id']]
            require(proof['org'] == sites[a['site_id']][0] and a['source_ref'] == url
                    and r['page'] == str(proof['page']), key + ' scope')
            scopes.add((a['site_id'], code))
        else:
            ref = url + ('#page=' + str(proof['page']) if proof['page'] else '')
            program = {'case': 'PROG-000011', 'kent': 'PROG-000014'}.get(doc, '')
            if doc == 'qloc':
                require(proof['org'] == 'ORG-000531' and r['site_id'] == 'SITE-000567'
                        and sites[r['site_id']] == packet['scopes']['ohio']['operator_and_location']
                        and not code and not r['request_url'] and r['access_mode'] == 'not_stated',
                        key + ' Westlake offer')
            if doc == 'tymex':
                require(proof['org'] == 'ORG-000617' and not code and not r['material']
                        and r['access_mode'] == 'not_stated' and not r['request_url']
                        and 'Confirm sample acceptance.' in r['restrictions'], key + ' Tymex')
            if doc == 'kent':
                require(proof['org'] == 'ORG-000503' and not code and not r['material']
                        and 'Staff operation' in r['restrictions'], key + ' Kent')
            if doc == 'case':
                require(proof['org'] == 'ORG-000502' and not code and not r['material']
                        and all(x in r['restrictions'] for x in proof['anchors']), key + ' Case Western')
            if doc == 'flex':
                require(proof['org'] == 'ORG-000342' and not code and not r['request_url']
                        and r['restrictions'] == 'Flexible packaging. ' + proof['anchors'][-1] + '.',
                        key + ' packaging offer')
            paid = doc == 'flex' or bool(program) or doc.startswith('d') or key in quoted
            require(r['host_org_id'] == proof['org'] and lab_finder.own_page(url, web[proof['org']])
                    and r['source_ref'] == ref and (key in quoted or doc == 'qloc' or not r['site_id'])
                    and r['program_id'] == program
                    and not r['equipment_id'] and (r['access_mode'] == 'fee_for_service') == paid,
                    key + ' listing')
    require(used >= {k for k in added if k.startswith('TST-')}, 'method citations')
    require(len(scopes) == 542 and len(packet['held']) == 11 and
            all((h['site'], h['code']) not in scopes for h in packet['held']), 'scope holds')


def render(con):
    atlas = build_site.Atlas(con)
    ctx = build_site.Ctx(atlas, None, dict(sha=BASE, date='2026-12-19', dirty=True),
                         build_site.DEFAULT_REPO, '2026-12-19', '2026-12-19')
    return build_site.build_labs_page(ctx)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--store', type=Path, required=True)
    p.add_argument('--db', type=Path, default=ROOT / 'build/polymer-atlas.db')
    args = p.parse_args()
    packet = json.loads(pinned((HERE / 'packet.json').read_bytes(), PACKET, 'packet'))
    read_sources(packet, args.store)
    rates, staff = [(args.store / packet['documents'][key]['path']).read_bytes() for key in ('kent', 'staff')]
    for defect in (b'Industry / IPP', b'40/30', b'Extra Staff Involvement', b'AMLCI research staff'):
        try:
            kent_services(rates.replace(defect, b'-'), staff.replace(defect, b'-'))
        except ValueError:
            continue
        raise ValueError('missed Kent defect ' + repr(defect))
    original = (args.store / packet['documents']['case']['path']).read_bytes()
    for defect in (b'Industry&nbsp;', b'$210', b'Full service'):
        try:
            case_services(original.replace(defect, b'-', 1))
        except ValueError:
            continue
        raise ValueError('missed Case Western table defect ' + repr(defect))
    with sqlite3.connect(args.db.resolve().as_uri() + '?mode=ro', uri=True) as db:
        verify(packet, db)
        scratch = sqlite3.connect(':memory:')
        db.backup(scratch)
    for change, reason in (
        ("UPDATE accreditation_scope_methods SET method_id='TST-000151' WHERE scope_method_id='LSM-000230'",
         'ACE scope property'),
        ("UPDATE accreditation_scope_methods SET material='Plastics' WHERE scope_method_id='LSM-000540'",
         'LAC-000011 material'),
        ("UPDATE accreditation_scope_methods SET material='' WHERE scope_method_id='LSM-000434'",
         'LAC-000009 material'),
        ("UPDATE accreditation_scope_methods SET material='' WHERE scope_method_id='LSM-000435'",
         'LAC-000009 material'),
        ("UPDATE accreditation_scope_methods SET material='Interior materials' WHERE scope_method_id='LSM-000436'",
         'LAC-000009 material'),
        ("UPDATE lab_accreditations SET site_id='SITE-000254' WHERE accreditation_id='LAC-000016'",
         'lab_accreditations SQLite'),
        ("UPDATE accreditation_scope_methods SET page=4 WHERE scope_method_id='LSM-000524'",
         'accreditation_scope_methods SQLite'),
        ("UPDATE accreditation_scope_methods SET page=4 WHERE scope_method_id='LSM-000448'",
         'accreditation_scope_methods SQLite'),
        ("UPDATE accreditation_scope_methods SET page=11 WHERE scope_method_id='LSM-000428'",
         'accreditation_scope_methods SQLite'),
        ("UPDATE lab_test_offerings SET host_org_id='ORG-000029' WHERE offering_id='LTO-000132'",
         'lab_test_offerings SQLite'),
        ("UPDATE lab_accreditations SET commercial_code='C1' WHERE accreditation_id='LAC-000012'",
         'lab_accreditations SQLite'),
        ("UPDATE lab_accreditations SET site_id='SITE-003106' WHERE accreditation_id='LAC-000013'",
         'lab_accreditations SQLite'),
        ("UPDATE accreditation_scope_methods SET restrictions='' WHERE scope_method_id='LSM-000333'",
         'accreditation_scope_methods SQLite'),
        ("UPDATE accreditation_scope_methods SET accreditation_id='LAC-000002' WHERE scope_method_id='LSM-000242'",
         'accreditation_scope_methods SQLite'),
        ("UPDATE lab_accreditations SET site_id='SITE-000001' WHERE accreditation_id='LAC-000009'",
         'lab_accreditations SQLite'),
        ("UPDATE equipment SET program_id='PROG-000011' WHERE equipment_id='EQP-000154'",
         'equipment SQLite'),
        ("UPDATE accreditation_scope_methods SET page=7 WHERE scope_method_id='LSM-000185'",
         'accreditation_scope_methods SQLite'),
    ):
        scratch.execute(change)
        try:
            verify(packet, scratch)
        except ValueError as err:
            require(str(err) == reason, 'unexpected failure ' + str(err))
        else:
            raise ValueError('missed change ' + change)
        finally:
            scratch.rollback()
    page = render(scratch)
    require(page.count('data-site="SITE-000567"') == 7 and
            'orgs/ORG-000531.html#SITE-000567' in page, 'Westlake service and scope')
    require(page.count('data-k="o"') == 136 and
            len(re.findall(r'<li [^>]*data-k="o"[^>]*data-a="fee_for_service"', page)) == 83,
            'rendered paid services')
    require(page.count('data-site="SITE-001816"') == 44 and
            'orgs/ORG-001740.html#SITE-001816' in page, 'Strongsville listings')
    require(page.count('>Request a quote</a>') == 61, 'rendered requests')
    for oid, url in scratch.execute('SELECT offering_id, request_url FROM lab_test_offerings'):
        block = page.split(f'data-record="{oid}"', 1)[1].split('</li>', 1)[0]
        links = re.findall(r'<a href="([^"]+)" [^>]*>Request a quote</a>', block)
        require(links == ([url] if url else []), oid + ' rendered request')
    keys = re.findall(r'data-record="([^"]+)"', page)
    expected = [row[0] for query in (
        "SELECT offering_id FROM lab_test_offerings WHERE coalesce(withdrawn_date,'')=''",
        "SELECT scope_method_id FROM accreditation_scope_methods JOIN lab_accreditations "
        "USING(accreditation_id) WHERE coalesce(withdrawn_date,'')=''",
        "SELECT equipment_id FROM equipment WHERE coalesce(withdrawn_date,'')=''")
        for row in scratch.execute(query)]
    require(sorted(keys) == sorted(expected) and len(keys) == len(set(keys)), 'rendered IDs')
    require([page.count(f'data-k="{k}"') for k in 'ose'] == [136, 560, 116], 'rendered counts')
    scratch.execute("UPDATE lab_test_offerings SET withdrawn_date='2026-12-19' WHERE offering_id='LTO-000035'")
    after = render(scratch)
    require(page.count('data-m="ASTM B117"') == 4 and after.count('data-m="ASTM B117"') == 3
            and 'data-record="LTO-000035"' not in after
            and after.count('data-m="ASTM G85"') == 2
            and all(f'data-record="{key}"' in after for key in ('LTO-000036', 'LSM-000420')) and
            [after.count(f'data-k="{k}"') for k in 'ose'] == [135, 560, 116], 'withdrawal')
    require(after.count('>Request a quote</a>') == 60, 'withdrawn request')
    try:
        compare(scratch)
    except ValueError as err:
        require(str(err) == 'lab_test_offerings SQLite', 'unexpected failure')
    else:
        raise ValueError('missed changed offer')
    print('PASS: 68 originals, 12 directory codes, 61 quote links, two Strongsville offers, 121 added offers (136 total), 542 added scope entries, 28 added instruments, 11 holds, five tables, SQLite and withdrawal')


if __name__ == '__main__':
    main()
