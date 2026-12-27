#!/usr/bin/env python3
"""Runs capture.py as a separate program against a fake archive on this machine. No outside request.

  python3 tasks/archive-kit-2026-12-25/test_capture.py"""
import csv, gzip, json, os, re, signal, subprocess, sys, tempfile, threading, time, unittest
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit

HERE = Path(__file__).resolve().parent
ACCESS, SECRET = "TESTaccess0001", "TESTsecret0002"
Q = "We mold rubber parts for pumps and valves in our own plant."
Q2 = "Every part is tested in our own laboratory before it ships."
ago = lambda days: (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y%m%d%H%M%S")
page = lambda *quotes: ("<html><body><nav>Home</nav><main><p>Hello.</p>" + "".join(f"<p>{q}</p>" for q in quotes)
                        + "</main></body></html>").encode()

RUN = """
import sys; sys.path.insert(0, sys.argv[1])
import capture, pathlib
capture.BASE = sys.argv[2]; capture.OUT = pathlib.Path(sys.argv[3]) / "captures"; capture.STATE = pathlib.Path(sys.argv[3]) / "state"
capture.PACE = dict.fromkeys(capture.PACE, 0.0)
capture.WAIT |= {"poll": .05, "job": 5, "fresh": (.05, .1, .2), "retry": (.05, .05), "busy": .05, "429": .1, "429max": .3}
capture.main(sys.argv[4:])
"""


class Fake(BaseHTTPRequestHandler):
    """Copies: {url: {timestamp: bytes}}. plan: {url: (timestamp, bytes) a save makes, or an error code}."""
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, status, body=b"", **headers):
        body = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        for k, v in headers.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        s, u = self.server, urlsplit(self.path)
        with s.lock:
            s.log.append(("GET", self.path, self.headers.get("Authorization")))
        if u.path == "/cdx/search/cdx":
            q = {k: v[0] for k, v in parse_qs(u.query).items()}
            if s.refuse > 0:
                s.refuse -= 1
                return self.reply(429, b"slow down", Retry_After=str(s.retry_after))
            rows = [[ts, q["url"], f"D{hash(b)}"] for ts, b in sorted(s.copies.get(q["url"], {}).items(), key=lambda x: x[0])
                    if b and q["from"] <= ts[:8] <= q["to"] and ts not in s.unlisted]
            return self.reply(200, [["timestamp", "original", "digest"]] + rows if rows else [])
        if u.path.startswith("/save/status/"):
            url, polls = s.jobs[u.path.rsplit("/", 1)[1]]
            if s.hold or polls == 0:
                s.jobs[u.path.rsplit("/", 1)[1]] = (url, 1)
                return self.reply(200, {"status": "pending"})
            made = s.plan[url]
            if isinstance(made, str):
                return self.reply(200, {"status": "error", "status_ext": "error:" + made, "message": s.echo})
            s.copies.setdefault(url, {})[made[0]] = made[1]
            return self.reply(200, {"status": "success", "timestamp": made[0], "original_url": s.lands.get(url, url)})
        m = re.fullmatch(r"/web/(\d{14})id_/(https?://.+)", self.path)
        if m:
            move = s.moves.get((m[1], m[2]))
            if move:
                return self.reply(302, Location=f"/web/{move}id_/{m[2]}")
            body = s.copies.get(m[2], {}).get(m[1])
            return self.reply(404) if body is None else self.reply(200, gzip.compress(body), Content_Encoding="gzip")
        self.reply(404)

    def do_POST(self):
        s = self.server
        form = parse_qs(self.rfile.read(int(self.headers["Content-Length"])).decode())
        with s.lock:
            s.log.append(("POST", form["url"][0], self.headers.get("Authorization")))
        if self.headers.get("Authorization") != f"LOW {ACCESS}:{SECRET}":
            return self.reply(401, {"message": "You need to be logged in"})
        if s.elsewhere:
            return self.reply(302, Location=s.elsewhere)
        job = f"spn2-{len(s.jobs):08d}"
        s.jobs[job] = (form["url"][0], 0)
        self.reply(200, {"url": form["url"][0], "job_id": job})


class CaptureTest(unittest.TestCase):
    def setUp(self):
        self.s = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        self.s.daemon_threads = True
        self.s.lock, self.s.log, self.s.copies, self.s.plan = threading.Lock(), [], {}, {}
        self.s.jobs, self.s.moves, self.s.lands = {}, {}, {}
        self.s.refuse, self.s.retry_after, self.s.hold, self.s.elsewhere, self.s.echo, self.s.unlisted = 0, "0", False, "", "", set()
        threading.Thread(target=self.s.serve_forever, daemon=True).start()
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.said = ""

    def tearDown(self):
        self.s.shutdown()
        self.s.server_close()
        self.tmp.cleanup()

    def list(self, *facts, name="one"):
        path = self.dir / f"{name}.csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["url", "quote", "record_id", "claim_type", "claim_detail", "page_sha256"])
            w.writerows([u, q, "ORG-000001", "activity", f"x; quote: {q}", ""] for u, q in facts)
        return path

    def start(self, *args, secret=SECRET):
        env = {k: v for k, v in os.environ.items() if "KEY" not in k and k.lower() not in ("http_proxy", "all_proxy")}
        env |= {"ARCHIVE_ORG_ACCESS_KEY": ACCESS, "ARCHIVE_ORG_SECRET_KEY": secret, "NO_PROXY": "127.0.0.1", "no_proxy": "127.0.0.1"}
        return subprocess.Popen([sys.executable, "-c", RUN, str(HERE), f"http://127.0.0.1:{self.s.server_port}", str(self.dir),
                                 *map(str, args)], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, env=env)

    def go(self, *args, code=0, **kw):
        p = self.start(*args, **kw)
        said, _ = p.communicate(timeout=60)
        self.said += said
        self.assertEqual(p.returncode, code, said)
        for name in ("one", "two"):
            f = self.dir / "captures" / name / "captures.csv"
            if f.exists() and name in {Path(str(a)).stem for a in args}:
                with open(f, newline="", encoding="utf-8") as fh:
                    return list(csv.DictReader(fh))
        return []

    def saves(self):
        return [x[1] for x in self.s.log if x[0] == "POST"]

    def test_existing_good_copy_is_used_and_nothing_is_saved(self):
        u, ts = "https://a.example.com/about", ago(100)
        self.s.copies[u] = {ts: page(Q, Q2), ago(20): page("Something else entirely.")}
        rows = self.go(self.list((u, Q), (u, Q2)))
        self.assertEqual([(r["result"], r["how"]) for r in rows], [("ADMITTED", "existing copy")] * 2)
        self.assertEqual(rows[0]["archive_ref"], f"https://web.archive.org/web/{ts}/{u}")
        self.assertEqual(rows[0]["capture"], f"https://web.archive.org/web/{ts}id_/{u}")
        self.assertEqual(rows[0]["captured_at"], f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}")
        sys.path.insert(0, str(HERE))
        import capture, hashlib
        self.assertEqual(rows[0]["capture_sha256"], hashlib.sha256(page(Q, Q2)).hexdigest())
        kept = self.dir / "state" / "copies" / f"capture-{rows[0]['capture_sha256'][:16]}.bin"
        self.assertEqual(kept.read_bytes(), page(Q, Q2))
        text = capture.gate.capture_text(page(Q, Q2))
        for r, q in zip(rows, (Q, Q2)):
            at = int(r["quote_offset"])
            self.assertEqual(text[at:at + len(q)], q)
        self.assertEqual(self.saves(), [])

    def test_copy_older_than_the_window_is_not_used(self):
        u = "https://old.example.com/"
        self.s.copies[u] = {ago(800): page(Q)}
        rows = self.go(self.list((u, Q)), "--look-only")
        self.assertEqual((rows[0]["result"], self.saves()), ("TRY_AGAIN", []))

    def test_copy_without_the_quote_leads_to_a_save_then_a_replay(self):
        u, new = "https://b.example.com/", ago(0)
        self.s.copies[u] = {ago(30): page("Nothing useful.")}
        self.s.plan[u] = (new, page(Q))
        rows = self.go(self.list((u, Q), (u, Q2)))
        self.assertEqual([(r["result"], r["how"]) for r in rows], [("ADMITTED", "new copy"), ("HELD", "")])
        self.assertIn(new, rows[0]["archive_ref"])
        self.assertEqual(rows[1]["reason"], "quote not in the copy's main text")
        self.assertEqual(self.saves(), [u])

    def test_quote_only_in_the_menu_is_not_admitted(self):
        u = "https://menu.example.com/"
        self.s.plan[u] = (ago(0), page("Hello.").replace(b"Home", Q.encode()))
        self.assertEqual(self.go(self.list((u, Q)))[0]["result"], "HELD")

    def test_429_waits_and_carries_on(self):
        u = "https://c.example.com/"
        self.s.copies[u], self.s.refuse = {ago(9): page(Q)}, 2
        self.assertEqual(self.go(self.list((u, Q)))[0]["result"], "ADMITTED")
        self.assertIn("slow down", self.said)

    def test_endless_429_stops_the_run_and_leaves_the_page_for_later(self):
        self.s.refuse = 1000
        self.assertEqual(self.go(self.list(("https://d.example.com/", Q)), code=2), [])
        self.assertLess(1000 - self.s.refuse, 12)
        self.assertIn("Run the same command again", self.said)

    def test_save_that_returns_an_older_copy_keeps_that_copys_date(self):
        u, asked, old = "https://e.example.com/", ago(0), ago(40)
        self.s.plan[u] = (old, page(Q))
        self.assertEqual(self.go(self.list((u, Q)))[0]["how"], "earlier copy the archive gave back")
        v = "https://f.example.com/"  # the save reports a new time and the replay redirects to the older copy
        self.s.copies[v], self.s.unlisted = {old: page(Q)}, {old}
        self.s.plan[v], self.s.moves[(asked, v)] = (asked, b""), old
        row = self.go(self.list((v, Q), name="two"))[0]
        self.assertEqual((row["result"], row["captured_at"]), ("ADMITTED", f"{old[:4]}-{old[4:6]}-{old[6:8]}"))
        self.assertIn(old, row["archive_ref"])

    def test_page_that_now_redirects_is_held(self):
        u = "https://g.example.com/about"
        self.s.plan[u], self.s.lands[u] = (ago(0), page(Q)), "https://g.example.com/"
        self.assertEqual(self.go(self.list((u, Q)))[0]["reason"], "the page now sends readers to another address")

    def test_unsafe_addresses_are_neither_sent_nor_written(self):
        bad = ["https://h.example.com/p?id=3", "https://h.example.com/" + "~" + "someone/", "https://h.example.com/x@y.com",
               "https://h.example.com/x%40y.com", "https://www.linkedin.com/company/x"]
        rows = self.go(self.list(*((u, Q) for u in bad)))
        self.assertEqual((rows, self.s.log), ([], []))
        self.assertEqual(self.said.count("never submitted"), 4)
        self.assertNotIn("example.com", self.said)

    def test_a_look_only_miss_is_saved_on_the_next_normal_run(self):
        u = "https://q.example.com/"
        self.s.copies[u], self.s.plan[u] = {ago(30): page("Nothing useful.")}, (ago(0), page(Q))
        self.assertEqual(self.go(self.list((u, Q)), "--look-only")[0]["result"], "TRY_AGAIN")
        self.assertEqual(self.go(self.list((u, Q)))[0]["result"], "ADMITTED")

    def test_a_new_copy_that_appears_late_is_picked_up_without_a_second_save(self):
        u, ts = "https://r.example.com/", ago(0)
        self.s.plan[u] = (ts, None)  # the save succeeds; the copy does not open yet
        self.assertEqual(self.go(self.list((u, Q)))[0]["reason"], "the new copy is not readable yet")
        self.s.plan[u] = (ts, page(Q))
        self.assertEqual(self.go(self.list((u, Q)))[0]["result"], "ADMITTED")
        self.assertEqual(self.saves(), [u])

    def test_a_quote_an_existing_copy_proves_is_kept_when_the_save_must_wait(self):
        u = "https://v.example.com/"
        self.s.copies[u], self.s.plan[u] = {ago(30): page(Q)}, "service-unavailable"
        todo = self.list((u, Q), (u, Q2))
        self.assertEqual([r["result"] for r in self.go(todo)], ["ADMITTED", "TRY_AGAIN"])
        self.s.plan[u] = (ago(0), page(Q, Q2))
        self.assertEqual([r["result"] for r in self.go(todo)], ["ADMITTED", "ADMITTED"])

    def test_look_only_reads_the_index_even_with_a_save_open(self):
        u, ts = "https://w.example.com/", ago(0)
        self.s.plan[u] = (ts, None)
        self.go(self.list((u, Q)))
        self.s.copies[u] = {ts: page(Q)}
        self.assertEqual(self.go(self.list((u, Q)), "--look-only")[0]["result"], "ADMITTED")

    def test_an_admitted_copy_that_has_aged_out_is_replaced(self):
        u = "https://x.example.com/"
        self.s.copies[u] = {ago(3): page(Q)}
        self.go(self.list((u, Q)))
        f = self.dir / "captures" / "one" / "captures.csv"
        now = ago(3)
        f.write_text(f.read_text().replace(f"{now[:4]}-{now[4:6]}-{now[6:8]}", "2020-01-01"), encoding="utf-8")
        self.assertEqual(self.go(self.list((u, Q)))[0]["captured_at"], f"{now[:4]}-{now[4:6]}-{now[6:8]}")

    def test_results_that_cannot_be_written_stop_the_run(self):
        u = "https://s.example.com/"
        self.s.copies[u] = {ago(3): page(Q)}
        (self.dir / "captures").write_text("in the way")
        self.go(self.list((u, Q)), code=2)
        self.assertIn("could not write the results file", self.said)
        self.assertIn("0 facts admitted", self.said)

    def test_a_row_without_a_quote_is_never_admitted(self):
        u = "https://t.example.com/"
        self.s.copies[u] = {ago(3): page(Q)}
        row = self.go(self.list((u, "")))[0]
        self.assertEqual((row["result"], row["quote_offset"]), ("COPY_ONLY", ""))

    def test_key_is_never_written_shown_or_sent_elsewhere(self):
        u, v = "https://i.example.com/", "https://j.example.com/"
        self.s.echo = f"failed for LOW {ACCESS}:{SECRET}"
        self.s.plan = {u: "blocked-url", v: (ago(0), page(Q))}
        rows = self.go(self.list((u, Q), (v, Q)))
        self.assertEqual([r["reason"] for r in rows], ["save failed: blocked-url", ""])
        self.go(self.list((u, Q), name="two"), secret="bad\nkey", code=1)  # http.client would print this one in its error
        kept = self.said + "".join(p.read_text(encoding="utf-8") for p in self.dir.rglob("*") if p.is_file())
        for secret in (ACCESS, SECRET, "bad\nkey"):
            self.assertNotIn(secret, kept)
        self.assertTrue(all(a is None for m, path, a in self.s.log if m == "GET" and not path.startswith("/save/")))

    def test_a_redirect_from_the_save_service_is_not_followed_with_the_key(self):
        thief = ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        thief.lock, thief.log = threading.Lock(), []
        threading.Thread(target=thief.serve_forever, daemon=True).start()
        self.s.elsewhere = f"http://127.0.0.1:{thief.server_port}/"
        self.assertEqual(self.go(self.list(("https://k.example.com/", Q)))[0]["result"], "TRY_AGAIN")
        self.assertEqual(thief.log, [])
        thief.shutdown()
        thief.server_close()

    def test_refused_keys_stop_the_run(self):
        self.assertEqual(self.go(self.list(("https://l.example.com/", Q)), secret="wrongsecret", code=2), [])
        self.assertIn("did not accept the keys", self.said)

    def test_ctrl_c_then_resume_does_not_repeat_finished_pages_or_open_saves(self):
        u, v = "https://m.example.com/", "https://n.example.com/"
        self.s.copies[u], self.s.plan[v], self.s.hold = {ago(5): page(Q)}, (ago(0), page(Q)), True
        todo = self.list((u, Q), (v, Q))
        p = self.start(todo, "--workers", 1)
        for _ in range(400):
            if any(x[1].startswith("/save/status/") for x in list(self.s.log)):
                break
            time.sleep(0.05)
        p.send_signal(signal.SIGINT)
        said, _ = p.communicate(timeout=20)
        self.assertEqual(p.returncode, 130, said)
        self.assertNotIn("Traceback", said)
        self.s.hold, before = False, len(self.s.log)
        rows = self.go(todo)
        self.assertEqual([r["result"] for r in rows], ["ADMITTED", "ADMITTED"])
        self.assertEqual(self.saves(), [v])  # the open save was picked up, not asked for again
        self.assertFalse(any(u in x[1] for x in self.s.log[before:]))
        after = len(self.s.log)
        self.go(todo)
        self.assertEqual(len(self.s.log), after)  # a finished list makes no request

    def test_a_silent_archive_stops_the_run(self):
        self.s.elsewhere = "http://127.0.0.1:9/"
        rows = self.go(self.list(*((f"https://p{i}.example.com/", Q) for i in range(30))), code=2)
        self.assertLess(len(rows), 16)
        self.assertEqual({r["result"] for r in rows}, {"TRY_AGAIN"})

    def write_archive_links(self, *refs):
        path = self.dir / "archive_links.csv"
        with open(path, "w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["evidence_id", "archive_ref", "captured_at", "created_by"])
            for i, (ts, orig) in enumerate(refs, 1):
                w.writerow([f"EVD-{i:06d}", f"https://web.archive.org/web/{ts}/{orig}",
                            f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", "seed"])
        return path

    def test_archive_links_reused_without_cdx_or_save(self):
        orig = "http://www.reuse.example.com/about/"
        wait_url = "https://reuse.example.com/about"
        ts = ago(45)
        self.s.copies[orig] = {ts: page(Q)}
        links = self.write_archive_links((ts, orig))
        rows = self.go(self.list((wait_url, Q)), "--archive-links", links)
        self.assertEqual([(r["result"], r["how"]) for r in rows], [("ADMITTED", "existing copy")])
        self.assertEqual(rows[0]["archive_ref"], f"https://web.archive.org/web/{ts}/{orig}")
        self.assertEqual(self.saves(), [])
        cdx_calls = [p for m, p, _ in self.s.log if m == "GET" and p.startswith("/cdx/")]
        self.assertEqual(cdx_calls, [], "should replay pre-seeded archive_links copy without hitting CDX")

    def test_expired_archive_link_is_ignored(self):
        u = "https://stale.example.com/about"
        old_ts = ago(800)
        self.s.copies[u] = {old_ts: page(Q)}
        links = self.write_archive_links((old_ts, u))
        rows = self.go(self.list((u, Q)), "--look-only", "--archive-links", links)
        self.assertEqual(rows[0]["result"], "TRY_AGAIN")
        replays = [p for m, p, _ in self.s.log if m == "GET" and f"/web/{old_ts}" in p]
        self.assertEqual(replays, [], "expired archive_links entry must never be replayed")

    def test_archive_link_missing_quote_falls_back_to_cdx_and_save(self):
        u = "https://fallback.example.com/about"
        ts_old, ts_new = ago(30), ago(0)
        self.s.copies[u] = {ts_old: page("Unrelated page text.")}
        self.s.plan[u] = (ts_new, page(Q))
        links = self.write_archive_links((ts_old, u))
        rows = self.go(self.list((u, Q)), "--archive-links", links)
        self.assertEqual([(r["result"], r["how"]) for r in rows], [("ADMITTED", "new copy")])
        self.assertEqual(self.saves(), [u])

    def test_daemon_recovers_after_429_cooldown_and_finishes(self):
        u = "https://daemon.example.com/"
        self.s.copies[u] = {ago(5): page(Q)}
        self.s.refuse = 6  # trips MAX_429 on cycle 1, then clears for cycle 2
        rows = self.go(self.list((u, Q)), "--daemon", "--cooldown-minutes", "0.002", "--max-cycles", "3")
        self.assertEqual([r["result"] for r in rows], ["ADMITTED"])
        self.assertIn("Daemon pausing after transient stop", self.said)
        self.assertIn("Daemon complete after 2 cycle(s)", self.said)

    def test_daemon_stops_immediately_on_bad_keys(self):
        u = "https://badkey-daemon.example.com/"
        self.go(self.list((u, Q)), "--daemon", "--cooldown-minutes", "0.001", "--max-cycles", "3",
                secret="wrongsecret", code=2)
        self.assertIn("did not accept the keys", self.said)
        self.assertNotIn("Daemon pausing", self.said)

    def read_captures(self, name):
        with open(self.dir / "captures" / name / "captures.csv", newline="", encoding="utf-8") as fh:
            return list(csv.DictReader(fh))

    def test_daemon_defers_failing_pages_caps_attempts_and_finishes_later_list(self):
        dead = [f"https://dead{i}.example.com/" for i in range(12)]
        good1 = [f"https://good{i}.example.com/" for i in range(24)]
        good2 = "https://list2.example.com/"
        for u in dead:
            self.s.plan[u] = "bad-gateway"
        for u in good1 + [good2]:
            self.s.plan[u] = (ago(0), page(Q))
        l1 = self.list(*((u, Q) for u in dead + good1), name="one")
        l2 = self.list((good2, Q), name="two")
        # Seed list 1 with an aborted first run so the dead pages sit at the head with TRY_AGAIN.
        self.go(l1, "--workers", "1", "--no-archive-links", code=2)
        before = len(self.s.log)
        self.go(l1, l2, "--workers", "1", "--daemon", "--max-page-attempts", "3",
                "--cooldown-minutes", "0.0001", "--max-cycles", "12", "--no-archive-links")
        r1 = {r["url"]: r["result"] for r in self.read_captures("one")}
        r2 = {r["url"]: r["result"] for r in self.read_captures("two")}
        for u in good1:
            self.assertEqual(r1.get(u), "ADMITTED", f"list 1 good page missed: {u}")
        self.assertEqual(r2.get(good2), "ADMITTED", "list 2 good page was starved")
        daemon_saves = {}
        for m, path, _ in self.s.log[before:]:
            if m == "POST":
                daemon_saves[path] = daemon_saves.get(path, 0) + 1
        for u in dead:
            self.assertLessEqual(daemon_saves.get(u, 0), 3, f"dead page exceeded cap: {u}")
            self.assertEqual(r1.get(u), "TRY_AGAIN")
        self.assertIn("12 page(s) exhausted after 3 attempts", self.said)
        self.assertIn("Daemon complete after", self.said)

    def test_daemon_fresh_start_does_not_starve_later_list(self):
        dead = [f"https://fdead{i}.example.com/" for i in range(12)]
        good1 = [f"https://fgood{i}.example.com/" for i in range(24)]
        good2 = "https://flist2.example.com/"
        for u in dead:
            self.s.plan[u] = "bad-gateway"
        for u in good1 + [good2]:
            self.s.plan[u] = (ago(0), page(Q))
        l1 = self.list(*((u, Q) for u in dead + good1), name="one")
        l2 = self.list((good2, Q), name="two")
        self.go(l1, l2, "--workers", "1", "--daemon", "--max-page-attempts", "3",
                "--cooldown-minutes", "0.0001", "--max-cycles", "12", "--no-archive-links")
        r1 = {r["url"]: r["result"] for r in self.read_captures("one")}
        r2 = {r["url"]: r["result"] for r in self.read_captures("two")}
        for u in good1:
            self.assertEqual(r1.get(u), "ADMITTED")
        self.assertEqual(r2.get(good2), "ADMITTED")
        counts = {}
        for u in self.saves():
            counts[u] = counts.get(u, 0) + 1
        for u in dead:
            self.assertLessEqual(counts.get(u, 0), 3)

    def test_daemon_retry_held_caps_attempts_and_exits(self):
        u = "https://held-daemon.example.com/"
        self.s.plan[u] = "blocked-url"
        rows = self.go(self.list((u, Q)), "--workers", "1", "--daemon", "--retry-held",
                       "--max-page-attempts", "3", "--max-cycles", "10", "--cooldown-minutes", "0.0001",
                       "--no-archive-links")
        self.assertEqual([r["result"] for r in rows], ["HELD"])
        self.assertEqual(len(self.saves()), 3)
        self.assertIn("1 page(s) exhausted after 3 attempts", self.said)

    def test_daemon_limit_applies_across_entire_run(self):
        dead = [f"https://limdead{i}.example.com/" for i in range(12)]
        for u in dead:
            self.s.plan[u] = "bad-gateway"
        self.go(self.list(*((u, Q) for u in dead)), "--workers", "1", "--daemon", "--limit", "9",
                "--max-cycles", "5", "--cooldown-minutes", "0.0001", "--no-archive-links")
        self.assertLessEqual(len(self.saves()), 9)
        self.assertEqual(len(self.saves()), 9)
        self.assertIn("--limit reached", self.said)

    def test_daemon_honors_retry_after_longer_than_cooldown(self):
        sys.path.insert(0, str(HERE))
        import capture
        self.assertEqual(capture.parse_retry_after(" 7200 "), 7200)
        self.assertEqual(capture.parse_retry_after(""), 0)
        self.assertEqual(capture.parse_retry_after("invalid"), 0)
        u = "https://retry-after.example.com/"
        self.s.copies[u] = {ago(2): page(Q)}
        self.s.refuse, self.s.retry_after = 1, "7200"
        l1 = self.list((u, Q))
        saved = (capture.BASE, capture.OUT, capture.STATE, capture.PACE, capture.WAIT, capture.time.sleep)
        sleeps = []
        orig_sleep = saved[5]
        try:
            capture.BASE = f"http://127.0.0.1:{self.s.server_port}"
            capture.OUT = self.dir / "captures"
            capture.STATE = self.dir / "state"
            capture.PACE = dict.fromkeys(capture.PACE, 0.0)
            capture.WAIT = capture.WAIT | {"poll": .01, "retry": (.01,), "429": 1.0, "429max": 10.0}
            capture.time.sleep = lambda sec: sleeps.append(sec) if sec >= 60 else orig_sleep(min(sec, 0.01))
            capture.main([str(l1), "--look-only", "--daemon", "--cooldown-minutes", "60",
                          "--max-cycles", "2", "--no-archive-links"])
        finally:
            capture.BASE, capture.OUT, capture.STATE, capture.PACE, capture.WAIT, capture.time.sleep = saved
        self.assertIn(7200.0, sleeps)
        self.assertEqual([r["result"] for r in self.read_captures("one")], ["ADMITTED"])

    def test_missing_explicit_archive_links_fails_closed(self):
        u = "https://missing-links.example.com/"
        self.s.copies[u] = {ago(2): page(Q)}
        missing = self.dir / "does-not-exist.csv"
        self.go(self.list((u, Q)), "--archive-links", missing, "--look-only", code=1)
        self.assertIn("--archive-links file not found", self.said)
        self.assertIn("does-not-exist.csv", self.said)
        rows = self.go(self.list((u, Q)), "--no-archive-links", "--look-only", code=0)
        self.assertEqual([r["result"] for r in rows], ["ADMITTED"])


if __name__ == "__main__":
    unittest.main()
