"""Local acceptance tests. --mixed compares a mixed correction batch with a local Git commit. --real BASE HEAD FOLDER BODY puts a batch that GitHub has through the route."""
import contextlib, csv, hashlib, io, json, multiprocessing, os, shutil, subprocess, sys, tempfile, time, unittest
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import dolt_route as route
import facts
import facts_dolt
import test_facts as sample

gate, run, sql = route.gate, route.run, route.sql
NAME, EMAIL = route.NAME, route.EMAIL
TODAY = date.today().isoformat()
SCRIPT = Path(route.__file__).resolve()


def git(root, *args):
    return run(root, "git", "-c", "user.name=" + NAME, "-c", "user.email=" + EMAIL, *args).decode().strip()


def keypair(root, name):
    key = root / name
    run(root, "ssh-keygen", "-q", "-t", "ed25519", "-N", "", "-C", "atlas", "-f", key)
    return key


def configure(db):
    run(db, "dolt", "config", "--local", "--add", "user.name", NAME, "user.email", EMAIL)
    route.identity(db)


def log_check(db, *args):
    log = run(db, "dolt", "log", *args).decode().splitlines()
    authors = [line for line in log if line.startswith("Author:")]
    if not authors or set(authors) != {f"Author: {NAME} <{EMAIL}>"}:
        raise AssertionError("unexpected author")


def clone(root, remote, name):
    run(root, "dolt", "clone", remote.as_uri(), name)
    configure(root / name)
    log_check(root / name)
    return root / name


def insert(table, rows):
    def quote(s):
        return "'" + s.replace("\\", "\\\\").replace("'", "''") + "'"
    return "".join(f"insert into {table} values " + ",".join(
        "(" + ",".join(map(quote, r)) + ")" for r in rows[i:i+1000]) + ";\n" for i in range(0, len(rows), 1000))


def complete_fixture(f):
    """Use real headers, the four joint venture edges and the IPEDS reference data for validate.py."""
    data = facts.ROOT / "data"
    for p in data.glob("*.csv"):
        if p.name.startswith(("organizations_", "sites_", "evidence_")) or p.name == "value_basis.csv":
            continue
        with p.open() as src:
            f.write("data/" + p.name, src.readline())
    shutil.copytree(data / "ipeds", f.root / "data/ipeds")
    for p in data.glob("ipeds_*.csv"):
        shutil.copyfile(p, f.root / "data" / p.name)
    with (data / "relationships.csv").open() as src:
        edges = [r | dict(created_by="old") for r in csv.DictReader(src)
                 if r["relationship_type"] == "parent_of" and r["to_org_id"] in ("ORG-002910", "ORG-004202")]
    f.write("data/relationships.csv", sample.table(edges[0], edges))
    ids = sorted({r[k] for r in edges for k in ("from_org_id", "to_org_id")})
    common = dict(sources="fixture", ring_primary="2", verification_tier="U", created_by="old", last_verified=TODAY)
    orgs = [dict(common, org_id=i, legal_name=i, monitor_watch="false", status="active", hq_state="OH",
                 hq_country="US", pic_member="false") for i in ["ORG-000001", *ids]]
    orgs[0].update(legal_name="Acme Polymer", website="https://acme.example/")
    sites = [dict(common, site_id="SITE-000001", org_id="ORG-000001", site_type="manufacturing_plant",
                  site_name="Acme", street_address="1 Main St", city="Akron", county="Summit", state="OH",
                  operating_status="active", county_source="physical_address")]
    for name, rows in (("organizations_OH.csv", orgs), ("sites_OH.csv", sites)):
        with (data / name).open() as src:
            f.write("data/" + name, sample.table([c for c in next(csv.reader(src)) if c not in facts.LABELS], rows))
    for table, records, start in (("organizations", ids, 3), ("sites", ["SITE-000001"], 2)):
        rows = [dict(evidence_id=f"EVD-{i:06}", record_table=table, record_id=rid, claim_type="existence",
                     claim_detail="A plant", source_class="own_site", source_ref=sample.PAGE, observed_date=TODAY,
                     tier_effect="supports_U", created_by="old") for i, rid in enumerate(records, start)]
        f.write(f"data/evidence_{table}_OH.csv", sample.table(facts.EVIDENCE, rows))
    f.commit()


def seed(root, tree, stale=False):
    db = root / "seed"
    db.mkdir()
    run(db, "dolt", "init", "-b", "main", "--name", NAME, "--email", EMAIL)
    configure(db)
    con = facts.database(tree)
    script = facts_dolt.schema() + route.FILE_SQL
    for t in ("record", "term", "fact"):
        script += insert(t, con.execute("select * from " + t).fetchall())
    con.close()
    if stale:  # Dolt accepts the keys. The trusted checkout must still refuse them.
        script += "insert into term values ('materials','stale_term');insert into record values ('ORG-999998');"
    sql(db, script + "call dolt_commit('-Am','Converted facts');")
    log_check(db)
    run(db, "dolt", "backup", "sync-url", (root / "base").as_uri())


def batch(name, n=1, record="ORG-000001", site=sample.PAGE):
    rows = []
    for i in range(n):
        url = f"{site}/atlas-test-{name}/{i}"
        archive = "https://web.archive.org/web/" + TODAY.replace("-", "") + "000000/" + url
        rows.append(sample.fact(record_id=record, batch=name, source_ref=url, archive_ref=archive, captured_on=TODAY))
    return rows


def packet(name, rows):
    proofs = []
    for e in facts.as_evidence({"test": sample.table(facts.COLS, rows)})[0]:
        f = next(f for f in rows if facts.fact_id(f) == e["evidence_id"])
        proofs.append(dict(evidence_id=e["evidence_id"], record_id=f["record_id"], claim_sha256=gate.claim_sha256(e),
                           capture=f["archive_ref"].replace("/" + f["source_ref"], "id_/" + f["source_ref"]), capture_date=TODAY,
                           capture_sha256=hashlib.sha256(sample.CAPTURE).hexdigest(), quote_offset="0",
                           verdict="VERIFIED", reader_family="Google", reader_date=TODAY))
    return {"BINDING_PROOF.csv": sample.table(gate.PROOF_COLS, proofs), "README.md": "Built by: Anthropic\n",
            "INPUTS.sha256": hashlib.sha256(sample.CAPTURE).hexdigest() + "  provenance/fixture.html\n",
            "AUDIT.md": f"Label: {name}\nResult: PASS\nSample: all\nReviewers: fixture\n"}


def proposal(name, rows, files, extra=""):
    return (f"call dolt_checkout('-b','{name}','main');" + extra
            + insert("fact", [[r[k] for k in facts.COLS] for r in rows])
            + insert("batch_file", [[rows[0]["batch"] if rows else name, p, v] for p, v in files.items()])
            + f"call dolt_commit('-Am','{name}');call dolt_checkout('main');")


def reviews(digest):
    return [dict(digest=digest, family=f, verdict="APPROVE") for f in ("OpenAI", "Google")]


def record(digest, count=40, claim="facts-x", source="own_sites"):
    return dict(builder="Anthropic", body=f"Claim: {claim}\nSources: {source}\nRows: facts +{count} ~0 -0\n",
                reviews=reviews(digest))


def expected(tree, rows, files):
    name = rows[0]["batch"]
    ordered = sorted(rows, key=lambda f: [f[k] for k in ("record_id", "field", "value", "evidence_id", "source_ref")])
    return facts.texts(tree) | {f"data/facts/{name}.csv": sample.table(facts.COLS, ordered)} | {
        f"tasks/{name}/{p}": v for p, v in files.items()}


class Route(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.root = root = Path(tmp.name).resolve()
        home = root / "home"
        home.mkdir()
        env = patch.dict(os.environ, HOME=str(home), TMPDIR=str(root), DOLT_CLI_NO_METRICS="1")
        env.start()
        cls.addClassCleanup(env.stop)
        fixture = sample.Tree()
        fixture.git = lambda *args: git(fixture.root, *args)
        fixture.setUp()
        cls.addClassCleanup(fixture.doCleanups)
        cls.prior = batch("prior", 2)
        old = date.today() - timedelta(days=45)
        saved = cls.prior[1]["archive_ref"]
        cls.prior[1].update(in_record="no", observed_on=old.isoformat(), captured_on=old.isoformat(),
                            archive_ref=saved.replace(TODAY.replace("-", ""), old.strftime("%Y%m%d"), 1))
        cls.listed = sample.fact(batch="prior", value="abs", basis="listed", quote="", in_record="no")
        cls.original = [*sample.OLD, *cls.prior, cls.listed]
        fixture.write("data/facts/prior.csv", sample.table(facts.COLS, [cls.listed, *cls.prior]))
        fixture.write("tasks/prior/AUDIT.md", packet("prior", [])["AUDIT.md"])
        complete_fixture(fixture)
        cls.tree = fixture.root
        cls.key = keypair(root, "key")
        cls.public = route.signing_key(cls.key)
        seed(root, cls.tree, stale=True)
        agent = clone(root, root / "base", "agent")
        cls.good = batch("good", 40)
        cls.files = packet("good", cls.good)
        cls.branches = {}
        script = ""
        for name in ("good", "second", "alone", "beside", "no-proof", "edit", "proof-edit", "duplicate", "bad-term",
                     "unknown", "stale-term", "stale-record", "reused", "removals-file", "removed", "columns", "dropped", "old", "escape", "code"):
            rows = cls.good if name == "good" else batch(name)
            extra = ""
            if name in ("alone", "beside"):
                bare = sample.fact(batch=name, basis="unproven", **sample.BARE)
                rows = [bare] if name == "alone" else [bare, *rows]
            if name == "duplicate":
                rows[0].update(value="epoxy", source_ref=sample.PAGE)
            if name == "bad-term":
                rows[0]["value"] = "no_such_term"
                extra = "insert into term values ('materials','no_such_term');"
            if name == "unknown":
                rows[0]["record_id"] = "ORG-999999"
                extra = "insert into record values ('ORG-999999');"
            if name == "stale-term":
                rows[0]["value"] = "stale_term"
            if name == "stale-record":
                rows[0]["record_id"] = "ORG-999998"
            if name == "reused":
                rows[0]["batch"] = "claude-code old-lane"
            files = packet(rows[0]["batch"], rows)
            if name == "removals-file":
                files["REMOVALS.csv"] = "evidence_id\n"
            if name == "no-proof":
                files["BINDING_PROOF.csv"] = sample.table(gate.PROOF_COLS, [])
            if name == "escape":
                files["../README.md"] = "outside"
            if name == "code":
                files["check.py"] = f"open({str(root / 'executed')!r},'w').close()"
            cls.branches[name] = rows, files
            script += proposal(name, rows, files, extra)
            mutation = {
                "edit": "update fact set note='after approval' where batch='edit'",
                "proof-edit": "update batch_file set content=concat(content,'changed') where path='BINDING_PROOF.csv'",
                "removed": "delete from fact where batch='before-facts'",
                "columns": "alter table fact add column extra text",
                "dropped": "drop table batch_file",
                "old": "update fact set note='hidden' where evidence_id='EVD-000001'",
            }.get(name)
            if mutation:
                script += f"call dolt_checkout('{name}');{mutation};call dolt_commit('-Am','mutation');call dolt_checkout('main');"
        drop = "delete from fact where batch='before-facts' or evidence_id='EVD-000001';"
        retire = "update fact set in_record='no' where batch='prior' and in_record='yes';"
        keys = "table,key,reason\nfacts,SITE-000001|materials|nylon_pa,wrong\nfacts,ORG-000001|materials|epoxy,wrong\nevidence,EVD-000001,wrong\n"
        line = "table,key,reason\nfacts,ORG-000001|materials|nylon_pa,wrong\n"
        cls.corrected = dict(cls.prior[0], quote="Acme Polymer molds nylon gears.")
        cls.first_copy = dict(sample.OLD[0], archive_ref=sample.SAVED, captured_on=sample.fact()["captured_on"], observed_on=TODAY)
        cls.resumed = dict(cls.prior[1], in_record="yes", quote=cls.corrected["quote"], archive_ref=saved,
                           observed_on=TODAY, captured_on=TODAY)
        target = "where batch='prior' and basis='quoted' and in_record='no';"
        for name, extra, manifest, proofs in (
            ("remove", drop, keys, []),
            ("retire", retire, line, []),
            ("missing-line", retire, "", []),
            ("held-key", retire, line + "facts,ORG-000001|materials|epoxy,wrong\n", []),
            ("bad-key", retire, line + "facts,ORG-888888|materials|abs,wrong\n", []),
            ("quote", f"update fact set quote='{cls.corrected['quote']}' where batch='prior' and in_record='yes';", "", []),
            ("copy", "update fact set archive_ref=replace(archive_ref,'000000/','000001/') where batch='prior' and in_record='yes';", "", []),
            ("first-copy", f"update fact set archive_ref='{sample.SAVED}', captured_on='{cls.first_copy['captured_on']}', "
                           f"observed_on='{TODAY}' where evidence_id='EVD-000001';", "", []),
            ("unquoted", "update fact set in_record='yes' where batch='prior' and basis='listed';", "", []),
            ("capture-only", f"update fact set captured_on='{TODAY}' {target}", "", []),
            ("observed-only", f"update fact set observed_on='{TODAY}' {target}", "", []),
            ("resume", f"update fact set in_record='yes', archive_ref='{saved}', quote='{cls.resumed['quote']}', "
                       f"captured_on='{TODAY}', observed_on='{TODAY}' {target}", "", [cls.resumed]),
            ("overlap", f"update fact set quote='{cls.corrected['quote']}' where batch='prior' and in_record='yes';", "", [cls.corrected]),
        ):
            files = packet(name, proofs)
            del files["INPUTS.sha256"]
            if not proofs:
                del files["BINDING_PROOF.csv"]
            if manifest:
                files["REMOVALS.csv"] = manifest
            cls.branches[name] = [], files
            script += proposal(name, [], files, extra)
        sql(agent, script)
        log_check(agent, "--all")
        run(agent, "dolt", "backup", "sync-url", (root / "proposals").as_uri())
        cls.db = cls.writer("writer")
        cls.start = route.main_head(cls.db)
        cls.records = root / "records.json"
        cls.digest = run(root, sys.executable, SCRIPT, "digest", cls.db, "good").decode().strip()
        cls.second = route.fetch(cls.db, "second")[1]
        cls.records.write_bytes(route.encode(record(cls.digest)))
        second = root / "second.json"
        second.write_bytes(route.encode(record(cls.second, 1)))
        cls.result = run(root, sys.executable, SCRIPT, "merge", cls.db, "good", cls.tree, cls.records, cls.key).decode().strip()
        cls.last = route.merge(cls.db, "second", cls.tree, second, cls.key)
        log_check(cls.db)
        cls.plants = cls.writer("plants")
        cls.plants_head = route.main_head(cls.plants)
        cls.agent = agent
        names = [n for n in cls.branches if n not in ("dropped", "columns")]
        raw = sql(agent, "".join(route.queries(n) for n in names))
        cls.held = {n: route.unpack(raw[i:i+4]) for n, i in zip(names, range(0, len(raw), 4), strict=True)}

    @classmethod
    def writer(cls, name):
        db = clone(cls.root, cls.root / "base", name)
        run(db, "dolt", "remote", "add", "proposal", (cls.root / "proposals").as_uri())
        return db

    def plant(self, name):
        return self.held[name]

    def reject(self, name, why, records=None, error=ValueError):
        if records is None:
            rows, files = self.branches[name]
            ordered = sorted(rows, key=lambda r: [r[k] for k in facts.COLS])
            docs = [dict(batch=name, path=p, content=v) for p, v in sorted(files.items())]
            records = reviews(hashlib.sha256(route.encode([ordered, docs])).hexdigest())
        path = self.root / "plant.json"
        count = len(self.branches[name][0]) if name in self.branches else 0
        path.write_bytes(route.encode(record("", count) | dict(reviews=records)))
        before = self.plants_head
        with self.assertRaisesRegex(error, why):
            route.merge(self.plants, name, self.tree, path, self.key)
        self.assertEqual(route.main_head(self.plants), before)

    def approved(self, name):
        return reviews(route.batch_delta((self.original, []), self.plant(name))[0])

    def test_D2_D7_D9_removals_overlap_and_release(self):
        db = self.writer("corrections")
        approvals = {}
        names = ("remove", "retire", "resume", "overlap")
        parents = sql(self.agent, "".join(f"select parents from dolt_log('{n}','--parents') limit 1;" for n in names))
        self.assertEqual(parents, [[{"parents": self.start}]] * len(names))
        for name in names:
            data = record("", 0) | dict(reviews=self.approved(name))
            data["body"] = data["body"].replace("~0 -0", "~0 -2" if name == "remove" else "~1 -0")
            path = self.root / (name + ".json")
            path.write_bytes(route.encode(data))
            approvals[name] = (db, name, self.tree, path, self.key)
        first = route.merge(*approvals["remove"])
        rows, files = route.snapshot(db, first)
        self.assertCountEqual(rows, self.original[2:])
        self.assertEqual({f["path"] for f in files}, {"README.md", "AUDIT.md", "REMOVALS.csv"})
        self.assertEqual(route.release_check(db, self.start, self.public), first)
        second = route.merge(*approvals["retire"])
        self.assertIn(dict(self.prior[0], in_record="no"), route.snapshot(db, second)[0])
        self.assertIn(self.corrected, self.plant("overlap")[0])
        with self.assertRaisesRegex(ValueError, "batch overlaps main"):
            route.merge(*approvals["overlap"])
        self.assertEqual(route.main_head(db), second)
        old = self.prior[1]
        self.assertIn(old, route.snapshot(db, second)[0])
        self.assertGreater((date.today() - date.fromisoformat(old["observed_on"])).days, 30)
        self.assertNotEqual(old["quote"], self.resumed["quote"])
        self.assertLess(old["captured_on"], self.resumed["captured_on"])
        self.assertEqual(self.resumed["observed_on"], TODAY)
        last = route.merge(*approvals["resume"])
        self.assertCountEqual(route.snapshot(db, last)[0], [self.listed, self.resumed, dict(self.prior[0], in_record="no")])
        self.assertEqual(route.release_check(db, self.start, self.public), last)
        sql(db, "delete from fact where value='abs';call dolt_commit('-Am','direct removal');")
        bad = route.main_head(db)
        self.assertNotIn(self.listed, route.snapshot(db, bad)[0])
        self.assertFalse((route.receipts(db) / bad).exists())
        with self.assertRaisesRegex(FileNotFoundError, bad):
            route.release_check(db, self.start, self.public)
        self.assertEqual(route.main_head(db), bad)

    def test_D3_exact_manifest(self):
        for name, extra in (("missing-line", ""), ("held-key", "epoxy"), ("bad-key", "ORG-888888")):
            rows, files = self.plant(name)
            self.assertIn(dict(self.prior[0], in_record="no"), rows)
            manifests = [f["content"] for f in files if f["path"] == "REMOVALS.csv"]
            if extra:
                self.assertIn(extra, manifests[0])
            else:
                self.assertFalse(manifests)
            self.reject(name, "REMOVALS.csv differs.*" + (extra or "nylon_pa"), self.approved(name))

    def test_D4_renewed_proofs(self):
        copy = self.prior[0]["archive_ref"].replace("000000/", "000001/")
        self.assertNotEqual(copy, self.prior[0]["archive_ref"])
        for name, changed, why in (("quote", self.corrected, "missing proof line"),
                                   ("copy", dict(self.prior[0], archive_ref=copy), "missing proof line"),
                                   ("first-copy", self.first_copy, "missing proof line"),
                                   ("unquoted", dict(self.listed, in_record="yes"), "no quoted fact")):
            rows, files = self.plant(name)
            self.assertNotIn(changed, self.original)
            self.assertIn(changed, rows)
            self.assertNotIn("BINDING_PROOF.csv", {f["path"] for f in files})
            self.reject(name, why, self.approved(name))

    def test_D5_date_alone(self):
        for name, col in (("capture-only", "captured_on"), ("observed-only", "observed_on")):
            rows, _ = self.plant(name)
            self.assertNotEqual(self.prior[1][col], TODAY)
            self.assertCountEqual(rows, [f | {col: TODAY} if f == self.prior[1] else f for f in self.original])
            self.reject(name, "date edit needs a changed quote or saved copy")

    def test_D5_held_fields(self):
        before = self.original, []
        valid, files = self.plant("overlap")
        self.assertIn(self.corrected, valid)
        self.assertTrue(route.batch_delta(before, (valid, files))[0])
        edits = dict(record_id="SITE-000001", field="processes", value="abs", source_ref=sample.PAGE,
                     source_class="press", basis="listed", tier="B", evidence_id="EVD-000099", batch="overlap", note="hidden")
        self.assertEqual(set(edits), set(facts.COLS) - {"quote", "archive_ref", "in_record", "captured_on", "observed_on"})
        for col, value in edits.items():
            for row in (self.prior[0], self.corrected):
                with self.subTest(column=col, beside_quote=row == self.corrected):
                    changed = row | {col: value}
                    self.assertNotIn(changed, self.original)
                    after = [changed if f == self.prior[0] else f for f in self.original]
                    self.assertIn(changed, after)
                    with self.assertRaisesRegex(ValueError, "edit a held fact"):
                        route.batch_delta(before, (after, files))
                    self.assertEqual(route.main_head(self.plants), self.plants_head)

    def test_D6_approvals_cover_removals_and_both_sides(self):
        rows, files = self.plant("remove")
        self.assertNotIn(sample.OLD[0], rows)
        changed = [dict(f, content=f["content"].replace("wrong", "duplicate")) for f in files]
        self.assertNotEqual(files, changed)
        for previous in ((rows + [sample.OLD[0]], files), (rows, changed)):
            digest = route.batch_delta((self.original, []), previous)[0]
            self.assertNotEqual(reviews(digest), self.approved("remove"))
            self.reject("remove", "both approvals", reviews(digest))
        rows, files = self.plant("overlap")
        alternate = [dict(f, quote="Previous words") if f == self.corrected else f for f in rows]
        self.assertNotEqual(alternate, rows)
        self.assertNotIn(dict(self.corrected, quote="Previous words"), self.original)
        for old, new in ((alternate, rows), (self.original, alternate)):
            digest = route.batch_delta((old, []), (new, files))[0]
            self.assertNotEqual(reviews(digest), self.approved("overlap"))
            self.reject("overlap", "both approvals", reviews(digest))

    def test_D10_old_files(self):
        rows, files = self.plant("good")
        extra, packet_files = self.plant("second")
        self.assertIn(self.good[0], rows)
        after = rows + [r for r in extra if r["batch"] == "second"]
        for changed in (files[1:], [dict(files[0], content="edited"), *files[1:]]):
            self.assertNotIn(files[0], changed)
            with self.assertRaisesRegex(ValueError, "held batch file"):
                route.batch_delta((rows, files), (after, changed + packet_files))
            self.assertEqual(route.main_head(self.db), self.last)

    def test_A1_forty(self):
        self.assertNotEqual(self.start, self.result)
        rows, files = route.snapshot(self.db, self.result)
        self.assertEqual(len(rows), len(self.original) + 40)
        self.assertEqual(len(files), 4)

    def test_A2_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            tree = Path(tmp).resolve()
            shutil.copytree(self.tree / "data", tree / "data")
            (tree / "tasks").mkdir()
            route.export(tree, route.snapshot(self.db, self.result))
            actual = facts.texts(tree) | {str(p.relative_to(tree)): p.read_bytes().decode() for p in tree.glob("tasks/*/*")}
            self.assertEqual(actual, expected(self.tree, self.good, self.files))

    def test_A3_same_base(self):
        [bases] = sql(self.agent, "select parents from dolt_log('good','--parents') limit 1;")
        self.assertEqual(bases, [{"parents": self.start}])
        self.assertEqual(sql(self.agent, "select parents from dolt_log('second','--parents') limit 1;"), [bases])
        self.assertEqual(len(route.snapshot(self.db, self.last)[0]), len(self.original) + 41)
        self.assertEqual(json.loads((route.receipts(self.db) / self.last).read_bytes())["body"]["digest"], self.second)

    def test_A5_release(self):
        self.assertEqual(route.release_check(self.db, self.start, self.public), self.last)

    def test_B1_direct_commit(self):
        db = self.writer("bypass")
        sql(db, "update fact set note='direct' where source_ref<>'';call dolt_commit('-Am','direct');")
        log_check(db)
        bad = route.main_head(db)
        self.assertNotEqual(bad, self.start)
        self.assertFalse((route.receipts(db) / bad).exists())
        with self.assertRaises(FileNotFoundError):
            route.release_check(db, self.start, self.public)
        self.assertEqual(route.main_head(db), bad)

    def test_B2_copied_and_wrong_signer(self):
        folder = route.receipts(self.db)
        first = folder / self.result
        original = first.read_bytes()
        self.addCleanup(first.write_bytes, original)
        first.write_bytes((folder / self.last).read_bytes())
        self.assertEqual(json.loads(first.read_bytes())["body"]["commit"], self.last)
        with self.assertRaisesRegex(ValueError, "receipt does not match"):
            route.release_check(self.db, self.start, self.public)
        self.assertEqual(route.main_head(self.db), self.last)
        key = keypair(self.root, "other")
        receipt = json.loads(original)
        receipt["signature"] = run(self.root, "ssh-keygen", "-Y", "sign", "-f", key, "-n", "atlas-facts",
                                   data=route.encode(receipt["body"])).decode()
        first.write_bytes(route.encode(receipt))
        self.assertEqual(route.verify(json.loads(first.read_bytes()), route.signing_key(key))["commit"], self.result)
        with self.assertRaises(subprocess.CalledProcessError):
            route.release_check(self.db, self.start, self.public)
        self.assertEqual(route.main_head(self.db), self.last)

    def test_B3_unproven(self):
        for name in ("alone", "beside"):
            added = [r["basis"] for r in self.plant(name)[0] if r["batch"] == name]
            self.assertCountEqual(added, ["unproven"] + (["quoted"] if name == "beside" else []))
            self.reject(name, "no quoted fact")

    def test_B4_missing_line(self):
        rows, files = self.plant("no-proof")
        self.assertTrue(any(r["batch"] == "no-proof" and r["quote"] for r in rows))
        self.assertEqual(next(r["content"] for r in files if r["path"] == "BINDING_PROOF.csv"), sample.table(gate.PROOF_COLS, []))
        self.reject("no-proof", "proof line")

    def test_B5_changed_fact(self):
        self.assertTrue(any(r["note"] == "after approval" for r in self.plant("edit")[0]))
        self.reject("edit", "both approvals")

    def test_B6_changed_proof(self):
        self.assertTrue(any(r["content"].endswith("changed") for r in self.plant("proof-edit")[1]))
        self.reject("proof-edit", "both approvals")

    def test_B7_approvals(self):
        a, b = reviews(self.digest)
        for records in ([a], [a, a], [a, b, b | dict(verdict="REFUTE")]):
            self.assertTrue(len({r["family"] for r in records}) == 1 or records[-1]["verdict"] == "REFUTE")
            self.reject("good", "both approvals", records)

    def test_B8_duplicate_bad_term_unknown(self):
        duplicate = self.plant("duplicate")[0]
        self.assertEqual(sum(r["source_ref"] == sample.PAGE and r["value"] == "epoxy" for r in duplicate), 2)
        self.reject("duplicate", "same fact")
        for name, field, value in (("bad-term", "value", "no_such_term"), ("unknown", "record_id", "ORG-999999")):
            self.assertIn(value, {r[field] for r in self.plant(name)[0]})
            self.reject(name, "reference table changed")
        self.assertNotIn(("materials", "stale_term"), facts.terms(self.tree))
        self.assertNotIn("ORG-999998", (self.tree / "data/organizations_OH.csv").read_text())
        for name, field, value in (("stale-term", "value", "stale_term"), ("stale-record", "record_id", "ORG-999998")):
            self.assertIn(value, {r[field] for r in self.plant(name)[0]})
            self.reject(name, value + ".*FOREIGN KEY constraint failed")

    def test_B9_removal_drop_and_columns(self):
        rows, files = self.plant("removed")
        self.assertNotIn("before-facts", {r["batch"] for r in rows})
        self.assertNotIn("REMOVALS.csv", {r["path"] for r in files})
        self.reject("removed", "REMOVALS.csv differs", self.approved("removed"))
        [tables], [schema] = [sql(self.agent, q)[0] for q in ("select count(*) as n from dolt_schema_diff('main','dropped') where from_table_name='batch_file'",
                                                            "show create table fact as of 'columns'")]
        self.assertEqual(tables["n"], 1)
        with self.assertRaises(subprocess.CalledProcessError):
            route.snapshot(self.agent, "dropped")
        self.reject("dropped", "schema or reference table changed")
        self.assertIn("`extra`", schema["Create Table"])
        self.reject("columns", "schema or reference table changed")
        self.assertIn("REMOVALS.csv", {r["path"] for r in self.plant("removals-file")[1]})
        self.reject("removals-file", "header must be table,key,reason")

    def test_B10_old_batch(self):
        rows, _ = self.plant("old")
        labels, result, _ = route.rules.parse_audit((self.tree / "tasks/a/AUDIT.md").read_text())
        self.assertIn("claude-code old-lane", labels)
        self.assertEqual(result, "PASS")
        self.assertTrue(any(r["batch"] == "old" for r in rows))
        self.assertTrue(any(r["batch"] == "claude-code old-lane" and r["note"] == "hidden" for r in rows))
        self.reject("old", "cannot edit a held fact")
        reuse = [r for r in self.plant("reused")[0] if r["batch"] == "claude-code old-lane"]
        self.assertEqual(len(reuse), 2)
        self.assertTrue(any("atlas-test-reused" in r["source_ref"] for r in reuse))
        self.reject("reused", "batch already held")

    def test_B11_cannot_inspect(self):
        with patch.object(facts, "check", side_effect=RuntimeError("checker crashed")) as crash:
            self.assertIsInstance(crash.side_effect, RuntimeError)
            self.reject("good", "checker crashed", error=RuntimeError)
            crash.assert_called_once()
        for name in ("facts.py", "facts.sql"):
            shutil.copyfile(SCRIPT.with_name(name), self.root / name)
        with patch.object(route, "__file__", str(self.root / "missing.py")):
            self.assertFalse((self.root / "check_row_loss.py").exists())
            self.reject("good", "check_row_loss.py", error=FileNotFoundError)
        write = facts_dolt.write_files

        def empty(rows, tree):
            self.assertTrue(rows)
            write([], tree)
            self.assertEqual(facts.load(facts.texts(tree)), [])

        with patch.object(facts_dolt, "write_files", empty):
            self.reject("good", "incomplete fact export")
        self.assertEqual(sql(self.agent, "select * from dolt_branches where name='absent'"), [[]])
        self.reject("absent", "dolt", reviews(self.digest), subprocess.CalledProcessError)

    def test_B12_interrupted(self):
        db = self.writer("interrupted")
        args = db, "good", self.tree, self.records, self.key
        with patch.object(route, "publish", side_effect=InterruptedError) as stop:
            with self.assertRaises(InterruptedError):
                route.merge(*args)
            stop.assert_called_once()
        after = route.main_head(db)
        self.assertNotEqual(after, self.start)
        self.assertTrue((route.receipts(db) / (after + ".pending")).exists())
        with self.assertRaises(FileNotFoundError):
            route.release_check(db, self.start, self.public)
        self.assertEqual(route.main_head(db), after)
        self.assertEqual(route.merge(*args), after)
        self.assertEqual(route.release_check(db, self.start, self.public), after)

    def test_B13_main_moves(self):
        db = self.writer("moving")
        check, checked = route.check, []

        def advance(*args):
            check(*args)
            checked.append(route.main_head(db))
            if len(checked) == 1:
                sql(db, "update fact set note='concurrent' where source_ref<>'';call dolt_commit('-Am','concurrent');")
                log_check(db)
                self.assertNotEqual(route.main_head(db), checked[0])
            else:
                self.assertNotEqual(*checked)
                raise ValueError("fresh check refused")

        with patch.object(route, "check", advance), self.assertRaisesRegex(ValueError, "fresh check refused"):
            route.merge(db, "good", self.tree, self.records, self.key)
        self.assertEqual(len(checked), 2)
        self.assertEqual(route.main_head(db), checked[1])

    def test_B14_paths_and_code(self):
        for name, path in (("escape", "../README.md"), ("code", "check.py")):
            self.assertIn(path, {r["path"] for r in self.plant(name)[1]})
            self.reject(name, "unsafe batch path")
            self.assertFalse(list(self.root.rglob("executed")))

    def test_builder_and_records(self):
        data = record(self.digest)
        for builder in ("Codex", "Gemini"):
            with self.assertRaisesRegex(ValueError, "OpenAI or Google built the batch"):
                route.approvals(data | dict(builder=builder), self.digest)
        with self.assertRaisesRegex(ValueError, "description builder mismatch"):
            route.approvals(data | dict(body="Built by: Google"), self.digest)
        receipt = json.loads((route.receipts(self.db) / self.result).read_bytes())
        self.assertEqual(route.verify(receipt, self.public)["builder"], "anthropic")
        path = self.root / "malformed.json"
        path.write_bytes(route.encode(data | dict(reviews=["wrong type"])))
        p = subprocess.run([sys.executable, SCRIPT, "merge", self.plants, "good", self.tree, path, self.key],
                           capture_output=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertTrue(p.stderr.startswith(b"refused: "))
        self.assertNotIn(b"Traceback", p.stderr)
        self.assertEqual(route.main_head(self.plants), self.plants_head)

    def test_export_checks(self):
        checkout = shutil.copytree(self.tree, self.root / "bad-county")
        (checkout / "tasks/link").symlink_to("QUEUE.md")
        sites = checkout / "data/sites_OH.csv"
        self.assertIn("physical_address", sites.read_text())
        sites.write_text(sites.read_text().replace("physical_address", "bad_county_source"))
        git(checkout, "add", ".")
        git(checkout, "commit", "-qm", "Invalid county source and linked file")
        body = record(self.digest)["body"]
        tree = self.root / "bad-export"
        tree.mkdir()
        log = io.StringIO()
        with contextlib.redirect_stderr(log), patch.object(route.rules, "check_size", wraps=route.rules.check_size) as size:
            with self.assertRaisesRegex(ValueError, "validate.py refused"):
                route.check(tree, checkout, (self.original, []), self.plant("good"), self.good, "good", "anthropic", body)
        self.assertIn("NOT RUN: " + route.rules.REPLAY_NOT_RUN, log.getvalue())
        self.assertEqual(size.call_args.args[0]["baseline_labels"], [])
        with patch.object(route.rules, "REPO", tree):
            for field, why in (("facts-x", "no claim"), ("own_sites", "not a source_id"), ("40", "row counts")):
                with self.assertRaisesRegex(ValueError, why):
                    route.paperwork(tree, self.good, "good", body.replace(field, "42"))
            inputs = tree / "tasks/good/INPUTS.sha256"
            inputs.write_text(inputs.read_text().replace("provenance/fixture.html", "tasks/link"))
            with self.assertRaisesRegex(ValueError, "has bad lines"):
                route.paperwork(tree, self.good, "good", body)

    def test_C1_private_key(self):
        self.assertEqual(self.key.stat().st_mode & 0o077, 0)
        self.assertEqual(route.signing_key(self.key), self.public)
        self.key.chmod(0o644)
        try:
            with self.assertRaisesRegex(ValueError, "owner-only"):
                route.signing_key(self.key)
        finally:
            self.key.chmod(0o600)
        for folder in (self.tree, self.db, self.root / "base"):
            fake = folder / "not-a-key"
            fake.touch(mode=0o600)
            with self.assertRaisesRegex(ValueError, "inside repository"):
                route.signing_key(fake)
            fake.unlink()

    def test_C2_identity(self):
        log_check(self.db, "--all")
        run(self.plants, "dolt", "config", "--local", "--add", "user.name", "wrong")
        try:
            self.reject("good", "wrong local Dolt identity")
        finally:
            configure(self.plants)

    def test_C3_file_remotes(self):
        for db in (self.agent, self.db, self.plants):
            remotes = json.loads((db / ".dolt/repo_state.json").read_bytes())["remotes"]
            self.assertTrue(remotes)
            for remote in remotes.values():
                self.assertTrue(remote["url"].startswith(self.root.as_uri() + "/"))


def attempt(root, name, branch, base, body, verdicts=("APPROVE", "APPROVE")):
    db = clone(root, root / "base", name)
    run(db, "dolt", "remote", "add", "proposal", (root / "proposals").as_uri())
    start, digest = route.main_head(db), route.fetch(db, branch)[1]
    records = root / (name + ".json")
    records.write_bytes(route.encode(dict(builder="Anthropic", body=body, reviews=[
        dict(r, verdict=v) for r, v in zip(reviews(digest), verdicts)])))
    result = subprocess.run([sys.executable, SCRIPT, "merge", db, branch, base, records, root / "key"], capture_output=True, text=True)
    if result.returncode:
        return db, start, None, result.stderr.strip()
    return db, start, result.stdout.strip(), ""


def plant(args):
    name, branch = args[1], args[2]
    db, start, head, why = attempt(*args)
    expected = {"edited-quote": "claim_sha256 differs", "missing-proof": "missing or invalid proof line", "real": "need both approvals"}
    if head or expected[branch] not in why or route.main_head(db) != start:
        raise AssertionError(f"{name} did not fail as expected: {why[:200]}")
    return f"{name} ({branch}): refused, {why[:120]}"


def mixed(base, name):
    """D1. Build the reference Git commit directly from the certificate CSV on a disposable full Atlas."""
    path = base / "data/facts/company-certifications-2026-12-29.csv"
    held = list(csv.DictReader(io.StringIO(path.read_text())))
    edit, drop, keep, retire = held[:4]
    assert [r["record_id"] for r in held[:4]] == ["ORG-000044", "ORG-000176", "ORG-000176", "ORG-000196"]
    assert all(r["in_record"] == "yes" for r in held[:4])
    shorter = edit["quote"].split(" Certificate valid")[0]
    assert shorter != edit["quote"]
    assert max(edit["captured_on"], edit["observed_on"]) < TODAY
    saved = "https://web.archive.org/web/" + TODAY.replace("-", "") + "000000/" + edit["source_ref"]
    edit.update(quote=shorter, archive_ref=saved, captured_on=TODAY, observed_on=TODAY)
    retire["in_record"] = "no"
    rows = batch(name, 2, edit["record_id"], "https://apvcoatings.com")
    for r in rows:
        r.update(field=edit["field"], value=edit["value"], quote=shorter, tier=edit["tier"])
    files = packet(name, [*rows, edit])
    eid = facts.fact_id(drop)
    files["REMOVALS.csv"] = ("table,key,reason\nfacts,ORG-000176|certifications|fda_registered,remove\n"
                             f"evidence,{eid},remove\narchive_links,{eid},remove\nfacts,ORG-000196|certifications|iso_45001,retire\n")
    path.write_text(sample.table(facts.COLS, [edit, keep, *held[3:]]))
    path.with_name(name + ".csv").write_text(sample.table(facts.COLS, rows))
    folder = base / "tasks" / name
    folder.mkdir()
    for p, content in files.items():
        (folder / p).write_text(content)
    git(base, "add", "-A")
    git(base, "commit", "-qm", "Mixed reference")
    expected = git(base, "rev-parse", "HEAD")
    git(base, "checkout", "-q", "HEAD^")
    extra = ("delete from fact where record_id='ORG-000176' and value='fda_registered';"
             "update fact set in_record='no' where record_id='ORG-000196' and value='iso_45001';"
             f"update fact set quote='{shorter}', archive_ref='{saved}', captured_on='{TODAY}', observed_on='{TODAY}' "
             "where record_id='ORG-000044' and value='iso_9001';")
    return expected, rows, files, extra


def real(base_ref, head_ref, folder, body):
    """Put a batch that GitHub has (head_ref on base_ref) through the route on temporary copies. The files must equal
    GitHub's byte for byte, and three plants in the same batch must be refused. The approvals are entered here: they are
    the ones on the pull request only as far as its facts and files are the ones its reviewers read."""
    is_mixed = head_ref is None
    body = "Claim: atlas-dolt-route-1231\nSources: company-websites\nRows: facts +2 ~2 -1\n" if is_mixed else Path(body).read_text()
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        (root / "home").mkdir()
        os.environ.update(HOME=str(root / "home"), TMPDIR=str(root), DOLT_CLI_NO_METRICS="1")
        repo, base = facts.ROOT, root / "checkout"
        common = git(repo, "rev-parse", "--path-format=absolute", "--git-common-dir")
        run(root, "git", "clone", "-q", "--reference", common, "--no-checkout", repo.as_uri(), base)
        git(base, "checkout", "-q", "--detach", git(repo, "rev-parse", base_ref))
        packet_dir = f"tasks/{folder}/"
        if is_mixed:
            repo = base
            head_ref, rows, files, extra = mixed(base, folder)
            names = list(files)
        else:
            extra = ""
            show = lambda p: run(repo, "git", "show", f"{head_ref}:{p}").decode()
            # Dolt carries facts and batch files only, so the claim must stand on GitHub's main first.
            (base / "tasks/QUEUE.md").write_text(show("tasks/QUEUE.md"))
            git(base, "commit", "-qam", "claim")
            rows = list(csv.DictReader(io.StringIO(show(f"data/facts/{folder}.csv"))))
            names = [p.removeprefix(packet_dir) for p in git(repo, "ls-tree", "-r", "--name-only", head_ref, packet_dir).split("\n")]
            files = {p: show(packet_dir + p) for p in names if p in route.ALLOWED}
        keypair(root, "key")
        seed(root, base)
        agent = clone(root, root / "base", "agent")
        proofs = files["BINDING_PROOF.csv"].splitlines(keepends=True)
        edited = [dict(rows[0], quote="Not " + rows[0]["quote"]), *rows[1:]]
        sql(agent, proposal("real", rows, files, extra))
        if not is_mixed:
            sql(agent, proposal("edited-quote", edited, files))
            sql(agent, proposal("missing-proof", rows, files | {"BINDING_PROOF.csv": "".join(proofs[:-1])}))
            assert edited[0] in route.snapshot(agent, "edited-quote")[0]
            docs = route.snapshot(agent, "missing-proof")[1]
            assert next(f["content"] for f in docs if f["path"] == "BINDING_PROOF.csv").splitlines(True) == proofs[:-1]
        run(agent, "dolt", "backup", "sync-url", (root / "proposals").as_uri())
        begin = time.monotonic()
        db, start, head, why = attempt(root, "writer", "real", base, body)
        if not head:
            raise AssertionError(why)
        print(f"{len(rows)} additions and {len(files)} batch files merged in {time.monotonic() - begin:.0f} seconds", flush=True)
        if route.release_check(db, start, route.signing_key(root / "key")) != head:
            raise AssertionError("wrong release")
        route.export(base, route.snapshot(db, head))
        git(base, "add", "-A")
        git(base, "commit", "-qm", "from Dolt")
        ours, theirs = (set(git(r, "ls-tree", "-r", ref, "data", "tasks").split("\n")) for r, ref in ((base, "HEAD"), (repo, head_ref)))
        if ours - theirs or {line.split("\t")[1] for line in theirs - ours} != {packet_dir + p for p in names if p not in route.ALLOWED}:
            raise AssertionError(sorted(ours ^ theirs)[:5])
        print(f"{len(ours)} files equal the Git commit byte for byte; not carried: {sorted(set(names) - route.ALLOWED)}", flush=True)
        if is_mixed:
            return
        git(base, "checkout", "-q", "HEAD^")
        with multiprocessing.get_context("fork").Pool(3) as pool:
            jobs = [(root, "w1", "edited-quote", base, body), (root, "w2", "missing-proof", base, body),
                    (root, "w3", "real", base, body, ("APPROVE", "REFUTE"))]
            print(*pool.map(plant, jobs), sep="\n")


if __name__ == "__main__":
    if sys.argv[1:] == ["--mixed"]:
        real("HEAD", None, "mixed", None)
    elif sys.argv[1:2] == ["--real"]:
        real(*sys.argv[2:])
    else:
        unittest.main(verbosity=2)
