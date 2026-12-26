#!/usr/bin/env python3
"""Find or make a public archive copy of each page on a waiting list, and test that the copy holds the quotes.

  python3 tasks/archive-kit-2026-12-25/capture.py tasks/archive-kit-2026-12-25/waiting/1-processes.csv
  ... capture.py LIST [LIST ...]            several lists, one after the other
  ... capture.py LIST --look-only           use copies that already exist; never ask for a new one; needs no keys
  ... capture.py LIST --limit 5             stop after five pages (a trial)
  ... capture.py LIST --retry-held          ask again about pages that were held

Each list writes captures/<list name>/captures.csv next to this script. Run the same command again to carry on after a
stop: finished pages are skipped, pages marked TRY_AGAIN are tried again. Ctrl-C stops it cleanly. The bytes of each
admitted copy are kept in build/archive-kit/copies/, which git ignores.

New copies go through archive.org's signed Save Page Now service. The two keys are read from environment variables
(KEY_VARS below, or name your own with --key-vars) and are sent only to the archive's save service: they are never
printed, logged or written. Standard library plus this repo's scripts/check_evidence_binding.py, whose capture_text and
decode_capture are the merge gate's own test of a copy."""
import argparse, collections, csv, hashlib, io, json, os, queue, re, sys, threading, time, urllib.error, urllib.parse, urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_evidence_binding as gate  # noqa: E402
from people_url import url_has_account  # noqa: E402

BASE = "https://web.archive.org"  # tests point this at a local fake server
OUT = HERE / "captures"
STATE = ROOT / "build" / "archive-kit"  # git-ignored: open save jobs, and the bytes of each admitted copy for the private store
ARCHIVE_LINKS = ROOT / "data" / "archive_links.csv"  # existing Atlas archive snapshots (reused when fresh & quote matches)
UA = "Mozilla/5.0 (compatible; EvidenceArchive/1.0)"  # names no person and no project
KEY_VARS = (("ARCHIVE_ORG_ACCESS_KEY", "ARCHIVE_ORG_SECRET_KEY"), ("IA_ACCESS_KEY_ID", "IA_SECRET_ACCESS_KEY"),
            ("SAVEPAGENOW_ACCESS_KEY", "SAVEPAGENOW_SECRET_KEY"))
COLS = ["url", "quote", "record_id", "claim_type", "claim_detail", "page_sha256"]
OUT_COLS = COLS + ["result", "reason", "how", "archive_ref", "captured_at", "capture", "capture_date", "capture_sha256",
                   "quote_offset", "same_bytes_as_page_read", "checked_at"]
# Seconds between requests of one kind, over all workers. The archive publishes 12 saves at once for a signed-in user and
# no per-minute figure; these are the paces earlier runs here used, and slower than the 30 lookups a minute common clients keep.
PACE = {"lookup": 5.0, "replay": 2.0, "save": 6.0, "status": 2.0}
WAIT = {"poll": 6.0, "job": 300.0, "fresh": (5, 15, 30, 60), "retry": (15, 60), "busy": 30.0, "429": 60.0, "429max": 1800.0}
MAX_429 = 6  # refusals in a row before the run stops
MAX_SILENT = 8  # pages in a row with no usable answer before the run stops
GONE = "the copy does not open (HTTP 404)"
LOOK = 3  # different existing copies to open for one page
MARGIN = 60  # days kept clear of the two-year edge, because the facts are dated when they land, after this run
FATAL_STOP_PREFIXES = ("stopped by you", "the archive did not accept the keys", "could not write the results file")


class Stop(Exception):
    """The run ends now; the page in hand keeps its place."""


class Again(Exception):
    """This page could not be settled today."""


def url_problem(url):
    """Why this address is never sent to the archive, or ''."""
    try:
        u = gate.capture_url(url)
        plain = urllib.parse.unquote(url)
        if u.query or "?" in url:
            return "query string"
        if url_has_account(url):
            return "personal account address"
        if "@" in plain or "mailto:" in plain.lower():
            return "holds an email address or @"
        if gate.site_corpus.linkedin_url(url) or re.search(r"https?:/", u.path, re.I) or "." not in u.hostname:
            return "not a page of its own public site"
    except ValueError:
        return "address the merge gate cannot read"
    return ""


def window(today):
    """SCHEMA 4.13: a copy counts if made in the two years ending on the row's observed_date."""
    return (today - timedelta(days=730 - MARGIN)).strftime("%Y%m%d"), (today + timedelta(days=1)).strftime("%Y%m%d")


def same_page(a, b):
    try:
        return gate.same_page(a, b)
    except ValueError:
        return False


def page_key(url):
    """Scheme/www/trailing-slash-insensitive key matching gate.same_page(), or None."""
    try:
        u = gate.capture_url(url)
        return u.hostname.removeprefix("www."), u.path.rstrip("/"), u.query
    except ValueError:
        return None


def load_known(out_dir, archive_links_path, since, until):
    """Return {page_key: [(ts, original), ...]} for fresh copies in prior captures and data/archive_links.csv."""
    known = {}

    def add(ref):
        m = gate.ARCHIVE_RE.fullmatch((ref or "").strip())
        if not m or not (since <= m[1][:8] <= until):
            return
        pk = page_key(m[3])
        if pk is None:
            return
        entry = (m[1], m[3])
        bucket = known.setdefault(pk, [])
        if entry not in bucket:
            bucket.append(entry)

    if out_dir.is_dir():
        for p in sorted(out_dir.glob("*/captures.csv")):
            try:
                for r in read_csv(p)[1]:
                    add(r.get("capture") or "")
            except (OSError, csv.Error):
                continue
    if archive_links_path and Path(archive_links_path).is_file():
        try:
            for r in read_csv(Path(archive_links_path))[1]:
                add(r.get("archive_ref") or "")
        except (OSError, csv.Error):
            pass
    for pk in known:
        known[pk] = sorted(known[pk], reverse=True)[:LOOK]
    return known


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *a, **k):  # a followed redirect would carry the key to another address
        return None


def parse_retry_after(value):
    raw = str(value or "").strip()
    return int(raw) if raw.isdigit() else 0


def resolve_archive_links(args):
    if args.no_archive_links:
        return None
    if args.archive_links is not None:
        if not args.archive_links.is_file():
            raise SystemExit(f"--archive-links file not found: {args.archive_links}")
        return args.archive_links
    return ARCHIVE_LINKS if ARCHIVE_LINKS.is_file() else None


class Archive:
    def __init__(self, keys=None):
        self.keys, self.stop, self.lock = keys, threading.Event(), threading.Lock()
        self.next, self.pause_until, self.refused, self.requested_wait = {}, 0.0, 0, 0.0
        self.why_stopped, self.opener = "", urllib.request.build_opener(NoRedirect)

    def sleep(self, seconds):
        if self.stop.wait(max(0, seconds)):
            raise Stop

    def halt(self, why):
        with self.lock:
            self.why_stopped = self.why_stopped or why
        self.stop.set()
        raise Stop

    def turn(self, kind):
        """Wait for this kind of request's next slot, and for any pause the archive asked for."""
        while True:
            with self.lock:
                now = time.monotonic()
                wait = max(self.next.get(kind, 0), self.pause_until) - now
                if wait <= 0:
                    self.next[kind] = now + PACE[kind]
            if self.stop.is_set():
                raise Stop
            if wait <= 0:
                return
            self.sleep(min(wait, 5))

    def ask(self, kind, path, form=None):
        """(status, headers, bytes). A 429 pauses every worker; trouble on the way is tried twice more."""
        tries = 0
        while True:
            self.turn(kind)
            headers = {"User-Agent": UA, "Accept-Encoding": "gzip" if kind == "replay" else "identity"}
            if kind in ("save", "status"):
                headers |= {"Accept": "application/json", "Authorization": "LOW " + ":".join(self.keys)}
            data = urllib.parse.urlencode(form).encode() if form else None
            try:
                with self.opener.open(urllib.request.Request(BASE + path, data, headers), timeout=60) as r:
                    status, head, body = r.status, r.headers, r.read(gate.MAX_CAPTURE_BYTES + 1)
            except urllib.error.HTTPError as e:
                status, head = e.code, e.headers
                try:
                    body = e.read(200_000)
                except Exception:
                    body = b""
            except Exception:  # refused, reset, timed out; the exception's text is never shown
                status, head, body = 0, {}, b""
            if status == 429 and not (kind == "save" and error_code(as_dict(body)) == "user-session-limit"):
                with self.lock:
                    self.refused += 1
                    n = self.refused
                    after = parse_retry_after(head.get("Retry-After"))
                    wait = max(after, min(WAIT["429"] * 2 ** (n - 1), WAIT["429max"]))
                    self.pause_until = max(self.pause_until, time.monotonic() + wait)
                    self.requested_wait = max(self.requested_wait, float(wait))
                if n >= MAX_429 or wait > 2 * WAIT["429max"]:
                    self.halt("the archive keeps asking us to slow down (429); run the same command again in a few hours")
                say(f"the archive asked us to slow down; waiting {wait:.0f} seconds")
                continue
            if kind in ("save", "status") and status in (401, 403):
                self.halt("the archive did not accept the keys")
            if status in (0, 500, 502, 503, 504, 520, 521, 522, 523, 524):
                if kind == "save" and status == 0:  # it may have been taken; a second request could make a second copy
                    raise Again("the save request got no answer")
                if tries < len(WAIT["retry"]):
                    self.sleep(WAIT["retry"][tries])
                    tries += 1
                    continue
                raise Again(f"the archive did not answer ({status or 'no connection'})")
            with self.lock:
                self.refused = 0
            return status, head, body

    def existing(self, url, since, until):
        """Copies of this page in the window that were HTTP 200 when made, newest first, one for each distinct body."""
        q = urllib.parse.urlencode({"url": url, "output": "json", "fl": "timestamp,original,digest", "from": since,
                                    "to": until, "filter": "statuscode:200", "limit": "-15"})
        status, _, body = self.ask("lookup", "/cdx/search/cdx?" + q)
        if status != 200:
            raise Again(f"the archive's index answered {status}")
        try:
            rows = json.loads(body or b"[]")[1:]
            found, seen = [], set()
            for ts, original, digest in sorted(rows, reverse=True):
                original = re.sub(r"^(https?://[^/:]+):(?:80|443)(?=/|$)", r"\1", original)
                if re.fullmatch(r"\d{14}", ts) and digest not in seen and same_page(original, url):
                    seen.add(digest)
                    found.append((ts, original))
            return found[:LOOK]
        except (ValueError, TypeError):
            raise Again("the archive's index sent something unreadable") from None

    def replay(self, ts, original, url, waits=()):
        """The stored bytes of one copy as (ts, original, bytes, text), or a reason string. A redirect to another copy of
        the same page is followed and that copy's own time is used, so a deduplicated save keeps its true date."""
        waits, hops = list(waits), 0
        while True:
            status, head, body = self.ask("replay", f"/web/{ts}id_/" + urllib.parse.quote(original, safe=":/%~!$&'()*+,;=-._"))
            if status in (301, 302, 307, 308) and hops < 3:
                m = re.search(r"/web/(\d{14})(?:id_)?/(https?://\S+)$", head.get("Location") or "")
                if m and same_page(m[2], url):
                    ts, original, hops = m[1], m[2], hops + 1
                    continue
                return "the copy redirects to another page"
            if status == 404 and waits:  # a new copy can take a minute to appear
                self.sleep(waits.pop(0))
                continue
            if status != 200:
                return GONE if status == 404 else f"the copy does not open (HTTP {status})"
            try:
                data = gate.decode_capture(body, head.get("Content-Encoding") or "")
                return ts, original, data, gate.capture_text(data)
            except Exception:  # too large, not UTF-8, an encoding the gate refuses
                return "the merge gate cannot read the copy"

    def save(self, url, jobs):
        """Ask for a new copy and wait for it: (ts, original), or a reason string. An open job from an earlier run is picked up."""
        job = jobs.get(url)
        began = time.monotonic()
        while not job:
            status, _, body = self.ask("save", "/save", {"url": url, "skip_first_archive": "1", "js_behavior_timeout": "0"})
            reply = as_dict(body)
            job, code = reply.get("job_id"), error_code(reply)
            if job and re.fullmatch(r"[\w-]{8,80}", str(job)):
                jobs.put(url, job)
                break
            job = None
            if code in PASSING - {"user-session-limit"} or not code:  # no code: not the save service's usual answer
                raise Again(f"save refused: {code or f'HTTP {status}'}")
            if code != "user-session-limit":
                return f"save refused: {code}"
            if time.monotonic() - began > WAIT["job"]:
                raise Again("too many saves open on this account")
            self.sleep(WAIT["busy"])
        began = time.monotonic()
        while time.monotonic() - began < WAIT["job"]:
            status, _, body = self.ask("status", f"/save/status/{job}")
            reply = as_dict(body)
            if reply.get("status") == "success" and re.fullmatch(r"\d{14}", str(reply.get("timestamp"))):
                original = str(reply.get("original_url") or url)  # the job stays open until its copy has been read
                if not same_page(original, url):
                    jobs.put(url, None)
                    return "the page now sends readers to another address"
                return str(reply["timestamp"]), original
            if reply.get("status") == "error" or status == 404:
                jobs.put(url, None)
                code = error_code(reply) or f"HTTP {status}"
                if code in PASSING or status == 404:  # 404: the archive has forgotten a job from an earlier run
                    raise Again(f"save failed: {code}")
                return f"save failed: {code}"
            self.sleep(WAIT["poll"])
        raise Again("the save is still running")


PASSING = {"bad-gateway", "bandwidth-limit-exceeded", "browsing-timeout", "celery", "gateway-timeout", "internal-server-error",
           "job-failed", "no-browsers-available", "proxy-error", "read-timeout", "service-unavailable",
           "soft-time-limit-exceeded", "too-many-daily-captures", "too-many-requests", "user-session-limit", "capture-location-error"}


def as_dict(body):
    try:
        reply = json.loads(body)
        return reply if isinstance(reply, dict) else {}
    except ValueError:
        return {}


def error_code(reply):
    """Only the archive's own short code is kept. Its free text is dropped, because it could repeat what we sent."""
    m = re.search(r"error:([a-z-]{3,40})", str(reply.get("status_ext") or reply.get("message") or ""))
    return m[1] if m else ""


class Jobs:
    """Save jobs still open, so a stopped run does not ask for the same page twice."""

    def __init__(self, path):
        self.path, self.lock = path, threading.Lock()
        self.asked = {}  # url -> when its save was asked for, archive time, less five minutes for clocks that differ
        try:
            self.open = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            self.open = {}

    def get(self, url):
        job, asked = self.open.get(url) or ("", "")
        if job:
            self.asked[url] = asked
        return job

    def put(self, url, job):
        with self.lock:
            self.open.pop(url, None)
            if job:
                self.asked[url] = (datetime.now(timezone.utc) - timedelta(minutes=5)).strftime("%Y%m%d%H%M%S")
                self.open[url] = (job, self.asked[url])
            replace(self.path, json.dumps(self.open, indent=0))


def replace(path, content):
    """Write beside the file and swap it in, so a stop never leaves half a file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(f"{path.name}.{threading.get_ident()}.tmp")
    with open(tmp, "wb") as fh:
        fh.write(content.encode("utf-8") if isinstance(content, str) else content)
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def place(rows, copy):
    """Offset of each row's quote in one copy's text, or -1."""
    return [copy[3].find(gate.norm_space(r["quote"])) for r in rows]


def settle(archive, url, rows, jobs, since, until, look_only, known=()):
    """The output rows for one page."""
    copies, trouble, how, later, old = [], "", "existing copy", None, None

    def whole(copy):
        copies.append(copy)
        return min(place(rows, copy)) >= 0

    done, tried = False, set()

    def look(found):
        nonlocal trouble
        for ts, original in found:
            if ts in tried:
                continue
            tried.add(ts)
            got = archive.replay(ts, original, url)
            if isinstance(got, str):
                trouble = got
            elif since <= got[0][:8] <= until and whole(got):
                return True
        return False

    try:
        if look_only or not jobs.get(url):  # copies another list already found come first: they cost no lookup
            done = look(known) or look(archive.existing(url, since, until))
        old = len(copies)
        if not done and not look_only:
            got = archive.save(url, jobs)
            if not isinstance(got, str):
                got = archive.replay(*got, url, waits=WAIT["fresh"])
                if got == GONE:
                    raise Again("the new copy is not readable yet")
                jobs.put(url, None)
            if isinstance(got, str):
                trouble = got
            elif not since <= got[0][:8] <= until:
                trouble = "the archive gave back a copy older than two years"
            else:
                whole(got)
                how = "earlier copy the archive gave back" if got[0] < jobs.asked.get(url, "") else "new copy"
    except Again as e:  # keep what an existing copy already proves; ask again only for the rest
        if not any(at >= 0 for c in copies for at in place(rows, c)):
            raise
        later, old = str(e), len(copies) if old is None else old
    out = []
    for r in rows:
        hits = [(n >= old, c, place([r], c)[0]) for n, c in enumerate(copies)]
        hits = [h for h in hits if h[2] >= 0]
        if r["quote"].strip() and len(gate.norm_space(r["quote"])) < 20:
            out.append(finish(r, "HELD", "quote under 20 characters"))
        elif hits:
            saved, copy, at = hits[-1] if hits[-1][0] else hits[0]
            quoted = bool(r["quote"].strip())
            out.append(finish(r, "ADMITTED" if quoted else "COPY_ONLY", "" if quoted else "the list gives no quote to test",
                              how if saved else "existing copy", copy, at if quoted else ""))
        elif later:
            out.append(finish(r, "TRY_AGAIN", later))
        elif look_only:  # never HELD: a new copy may still hold the quote
            out.append(finish(r, "TRY_AGAIN", trouble or "no existing copy holds the quote; run without --look-only"))
        elif copies and (not trouble or len(copies) > old):
            out.append(finish(r, "HELD", "quote not in the copy's main text"))
        else:
            out.append(finish(r, "HELD", trouble or "no copy"))
    return out


def finish(row, result, reason, how="", copy=None, at=None):
    got = {c: row.get(c, "") for c in COLS} | dict.fromkeys(OUT_COLS[len(COLS):], "")
    got |= dict(result=result, reason=reason, how=how, checked_at=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"))
    if copy:
        ts, original, data, _ = copy
        day, sha = f"{ts[:4]}-{ts[4:6]}-{ts[6:8]}", hashlib.sha256(data).hexdigest()
        kept = STATE / "copies" / f"capture-{sha[:16]}.bin"  # the name the store's provenance folders use
        if not kept.exists():
            replace(kept, data)
        got |= dict(archive_ref=f"https://web.archive.org/web/{ts}/{original}", captured_at=day,
                    capture=f"https://web.archive.org/web/{ts}id_/{original}", capture_date=day, capture_sha256=sha,
                    quote_offset=str(at),
                    same_bytes_as_page_read=("yes" if sha == row["page_sha256"] else "no") if row.get("page_sha256") else "")
    return got


def key(row):
    return tuple(row[c] for c in COLS)


def read_csv(path):
    with open(path, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh, strict=True)
        rows = list(reader)
    return reader.fieldnames or [], rows


def as_csv(rows):
    text = io.StringIO()
    w = csv.DictWriter(text, OUT_COLS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return text.getvalue()


def say(text):
    end = "\n" if not sys.stdout.isatty() else "\033[K\n"
    print(("\r" if sys.stdout.isatty() else "") + text, end=end, flush=True)


def is_fatal_stop(reason):
    return any((reason or "").startswith(p) for p in FATAL_STOP_PREFIXES)


class DaemonState:
    """Per-daemon-run attempt tracking and retry deferral across cycles."""

    def __init__(self, max_attempts):
        self.max_attempts = max_attempts
        self.attempts = {}
        self.failed = set()
        self.lock = threading.Lock()

    def seed_failed(self, urls):
        with self.lock:
            self.failed.update(urls)

    def record(self, url, settled_ok):
        with self.lock:
            self.attempts[url] = self.attempts.get(url, 0) + 1
            if settled_ok:
                self.failed.discard(url)
            else:
                self.failed.add(url)

    def is_exhausted(self, url):
        return self.attempts.get(url, 0) >= self.max_attempts


def read_list_state(path, since, skip, emit_unsafe=False):
    """Return (target, rows, pages, done, todo) for one waiting list."""
    header, rows = read_csv(path)
    if header != COLS:
        raise SystemExit(f"{path.name}: the header must be {','.join(COLS)}")
    target = OUT / path.stem / "captures.csv"
    done = {}
    if target.exists():
        header, old = read_csv(target)
        if header != OUT_COLS:
            raise SystemExit(f"{target}: not a file this script wrote")
        done = {key(r): r for r in old if not r["capture_date"] or r["capture_date"].replace("-", "") >= since}  # aged out: find another
    unsafe = collections.Counter(url_problem(r["url"]) for r in rows)
    rows = [r for r in rows if not url_problem(r["url"])]
    if emit_unsafe:
        for why, n in unsafe.items():  # not sent, and not copied into a file that gets pushed
            if why:
                say(f"{path.stem}: {n} facts skipped, address never submitted: {why}")
    pages = {}
    for r in rows:
        pages.setdefault(r["url"], {})[key(r)] = r  # one request per page, however many facts rest on it
    todo = [u for u, rs in pages.items() if any(done.get(k, {}).get("result") not in skip for k in rs)]
    return target, rows, pages, done, todo


def seed_prior_failed(lists, since, skip, state):
    """Defer pages already marked TRY_AGAIN so untried pages and later lists run first."""
    for path in lists:
        _, _, _, done, todo = read_list_state(path, since, skip)
        prior = {u for u in todo if any(r["result"] == "TRY_AGAIN" for r in done.values() if r["url"] == u)}
        state.seed_failed(prior)


def count_daemon_remaining(lists, since, skip, state):
    """Return (eligible, exhausted) page counts across all lists for this daemon run."""
    eligible, exhausted = 0, 0
    for path in lists:
        _, _, _, _, todo = read_list_state(path, since, skip)
        for u in todo:
            if state.is_exhausted(u):
                exhausted += 1
            else:
                eligible += 1
    return eligible, exhausted


def run(path, archive, args, budget, daemon_state=None, retry_phase=None, cycle_failed=()):
    """One list (or one retry phase of it). Returns (remaining_budget, remaining_pages, transient_stop)."""
    since, until = window(date.today())
    skip = ("ADMITTED", "COPY_ONLY") if args.retry_held else ("ADMITTED", "COPY_ONLY", "HELD")
    target, rows, pages, done, todo = read_list_state(path, since, skip, emit_unsafe=(retry_phase in (None, "untried")))
    if daemon_state is not None:
        todo = [u for u in todo if not daemon_state.is_exhausted(u)]
        if retry_phase == "untried":
            todo = [u for u in todo if u not in cycle_failed]
        elif retry_phase == "failed":
            todo = sorted((u for u in todo if u in cycle_failed), key=lambda u: daemon_state.attempts.get(u, 0))
        if not todo:
            return budget, 0, False
    known = load_known(OUT, args.archive_links, since, until)
    seeded = sum(1 for u in todo if known.get(page_key(u)))
    seed_note = f" ({seeded} pre-seeded from known/archive_links)" if seeded else ""
    phase_note = f" [{retry_phase}]" if retry_phase else ""
    say(f"{path.stem}{phase_note}: {len(rows)} facts on {len(pages)} pages; {len(pages) - len(todo)} pages already done or deferred, {len(todo)} to do{seed_note}")
    if budget is not None:
        todo = todo[:budget]
    work, lock, began, count, silent, attempted = queue.SimpleQueue(), threading.Lock(), time.monotonic(), [0], [0], [0]
    for u in todo:
        work.put(u)
    jobs = Jobs(STATE / f"{path.stem}.jobs.json")

    def keep(url, got):
        with lock:
            new = done | {key(r): r for r in got}
            replace(target, as_csv([new[key(r)] for r in rows if key(r) in new]))
            done.update(new)  # only what is on disk counts as done
            count[0] += 1
            left = (time.monotonic() - began) / count[0] * (len(todo) - count[0])
            line = f"{path.stem} {count[0]}/{len(todo)}  {got[0]['result']:<9} {url[:60]}  about {left / 60:.0f} min left"
            print(("\r" + line + "\033[K") if sys.stdout.isatty() else line, end="" if sys.stdout.isatty() else "\n", flush=True)

    def worker():
        while not archive.stop.is_set():
            try:
                url = work.get_nowait()
            except queue.Empty:
                return
            mine = list(pages[url].values())
            hit_silent = False
            try:
                got = settle(archive, url, mine, jobs, since, until, args.look_only, known.get(page_key(url), ()))
                with lock:
                    silent[0] = 0
            except Again as e:
                got = [finish(r, "TRY_AGAIN", str(e)) for r in mine]
                with lock:
                    silent[0] += 1
                    hit_silent = silent[0] >= MAX_SILENT
            except Stop:
                return
            except Exception as e:  # one odd page must not end the run; only the kind of error is kept
                got = [finish(r, "TRY_AGAIN", "unexpected " + type(e).__name__) for r in mine]
            # an admitted fact is never traded for a worse answer on a later pass
            merged = [done[key(r)] if done.get(key(r), {}).get("result") == "ADMITTED" else r for r in got]
            if daemon_state is not None:
                daemon_state.record(url, all(r["result"] in skip for r in merged))
            with lock:
                attempted[0] += 1
            try:
                keep(url, merged)
            except OSError as e:
                archive.why_stopped = archive.why_stopped or f"could not write the results file ({type(e).__name__})"
                archive.stop.set()
            if hit_silent:
                archive.why_stopped = archive.why_stopped or f"{MAX_SILENT} pages in a row got no usable answer from the archive"
                archive.stop.set()

    crew = [threading.Thread(target=worker, daemon=True) for _ in range(min(args.workers, max(1, len(todo))))]
    for t in crew:
        t.start()
    try:
        while any(t.is_alive() for t in crew):
            time.sleep(0.1)
    except KeyboardInterrupt:
        archive.why_stopped = archive.why_stopped or "stopped by you"
        archive.stop.set()
    for t in crew:
        t.join(timeout=5)
    remaining_budget = None if budget is None else max(0, budget - attempted[0])
    with lock:  # nothing is half written after this point
        tally = {k: sum(r["result"] == k for r in done.values()) for k in ("ADMITTED", "HELD", "TRY_AGAIN", "COPY_ONLY")}
        remaining = sum(1 for u, rs in pages.items() if any(done.get(k, {}).get("result") not in skip for k in rs))
        say(f"{path.stem}: {tally['ADMITTED']} facts admitted, {tally['HELD']} held, {tally['TRY_AGAIN']} to try again"
            + (f", {tally['COPY_ONLY']} copies with no quote to test" if tally["COPY_ONLY"] else "") + f". {target}")
        if archive.stop.is_set():
            if not args.daemon or is_fatal_stop(archive.why_stopped):
                say(f"Stopped: {archive.why_stopped}. Run the same command again to carry on.")
                sys.stdout.flush()
                os._exit(130 if archive.why_stopped == "stopped by you" else 2)  # a worker may still be waiting on the network
            say(f"Daemon pausing after transient stop: {archive.why_stopped}")
            return remaining_budget, remaining, True
    return remaining_budget, remaining, False


def read_keys(names):
    for a, b in ([tuple(names)] if names else KEY_VARS):
        pair = (os.environ.get(a, "").strip(), os.environ.get(b, "").strip())
        if all(pair):
            if not all(re.fullmatch(r"[A-Za-z0-9_+/=-]{4,200}", k) for k in pair):
                raise SystemExit(f"{a} or {b} holds characters a key never has. Set them again.")
            return pair
    want = " and ".join(names) if names else "; or ".join(f"{a} and {b}" for a, b in KEY_VARS)
    raise SystemExit(f"No archive.org keys found. Set {want}. Get them at https://archive.org/account/s3.php. "
                     "Or use --look-only, which needs none.")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("lists", nargs="+", type=Path)
    ap.add_argument("--look-only", action="store_true", help="never ask for a new copy; needs no keys")
    ap.add_argument("--retry-held", action="store_true", help="ask again about held pages")
    ap.add_argument("--limit", type=int, help="stop after this many pages")
    ap.add_argument("--workers", type=int, default=4, choices=range(1, 7), help="pages in hand at once (default 4)")
    ap.add_argument("--key-vars", nargs=2, metavar=("ACCESS", "SECRET"), help="names of the two environment variables")
    ap.add_argument("--archive-links", type=Path, default=None,
                    help="CSV of existing Wayback links to try before CDX (default: data/archive_links.csv if present)")
    ap.add_argument("--no-archive-links", action="store_true", help="do not pre-seed from archive_links.csv")
    ap.add_argument("--daemon", action="store_true",
                    help="keep running unattended across 429/silent cooldowns until all lists finish")
    ap.add_argument("--cooldown-minutes", type=float, default=60.0,
                    help="minutes to sleep between daemon cycles after a transient stop (default 60)")
    ap.add_argument("--max-cycles", type=int, default=0,
                    help="max daemon cycles (0 = unlimited; exits 2 if pages still remain)")
    ap.add_argument("--max-page-attempts", type=int, default=3,
                    help="max attempts per page across a daemon run before skipping it (default 3)")
    args = ap.parse_args(argv)
    if len({p.stem for p in args.lists}) != len(args.lists):
        raise SystemExit("Two lists share a name; their results would mix.")
    if args.cooldown_minutes < 0:
        raise SystemExit("--cooldown-minutes must be nonnegative.")
    if args.max_page_attempts < 1:
        raise SystemExit("--max-page-attempts must be at least 1.")
    args.archive_links = resolve_archive_links(args)
    keys = None if args.look_only else read_keys(args.key_vars)
    skip = ("ADMITTED", "COPY_ONLY") if args.retry_held else ("ADMITTED", "COPY_ONLY", "HELD")
    daemon_state = DaemonState(args.max_page_attempts) if args.daemon else None
    if daemon_state is not None:
        since, _ = window(date.today())
        seed_prior_failed(args.lists, since, skip, daemon_state)
    budget, cycle = args.limit, 0
    while True:
        cycle += 1
        archive, transient_stop = Archive(keys), False
        if not args.daemon:
            for path in args.lists:
                budget, _, _ = run(path, archive, args, budget)
                if budget is not None and budget <= 0:
                    break
            return
        cycle_failed = set(daemon_state.failed)
        for retry_phase in ("untried", "failed"):
            for path in args.lists:
                if budget is not None and budget <= 0:
                    break
                budget, _, stopped = run(path, archive, args, budget, daemon_state, retry_phase, cycle_failed)
                if stopped:
                    transient_stop = True
                    break
            if transient_stop or (budget is not None and budget <= 0):
                break
        since, _ = window(date.today())
        eligible, exhausted = count_daemon_remaining(args.lists, since, skip, daemon_state)
        exhausted_note = f" ({exhausted} page(s) exhausted after {args.max_page_attempts} attempts)" if exhausted else ""
        if eligible == 0:
            say(f"Daemon complete after {cycle} cycle(s){exhausted_note}.")
            return
        if budget is not None and budget <= 0:
            say(f"Daemon complete after {cycle} cycle(s) (--limit reached){exhausted_note}.")
            return
        if not transient_stop and args.look_only:
            say(f"Daemon complete after {cycle} cycle(s){exhausted_note}.")
            return
        if args.max_cycles > 0 and cycle >= args.max_cycles:
            say(f"Daemon reached --max-cycles {args.max_cycles} with {eligible} page(s) still remaining{exhausted_note}.")
            sys.exit(2)
        cooldown_s = args.cooldown_minutes * 60.0
        wait_s = max(cooldown_s, archive.requested_wait)
        if archive.requested_wait > cooldown_s:
            say(f"Daemon cycle {cycle} finished ({eligible} page(s) eligible); honoring archive wait and sleeping {wait_s:.0f}s...")
        else:
            say(f"Daemon cycle {cycle} finished ({eligible} page(s) eligible); sleeping {args.cooldown_minutes:g} min before retry...")
        try:
            time.sleep(wait_s)
        except KeyboardInterrupt:
            say("Stopped: stopped by you. Run the same command again to carry on.")
            sys.exit(130)


if __name__ == "__main__":
    main()
