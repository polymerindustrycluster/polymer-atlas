"""Read 60 archived pages through the merge check's own paced() and print each wait."""
import sys, time
sys.path.insert(0, "scripts"); import check_evidence_binding as gate
t0 = time.time(); said = lambda *x: print(round(time.time() - t0), *x, flush=True)
def wait(s):
    if s != 4: said("wait", s)
    time.sleep(s)
get = gate.paced(gate.fetch_url, wait); bad = 0
for n, url in enumerate(open("tasks/archive-pace-2026-12-29/urls.txt").read().split(), 1):
    try: said(n, "ok", len(get(url)))
    except Exception as e: bad += 1; said(n, "LOST", type(e).__name__, e)
said("lost", bad); sys.exit(bool(bad))
