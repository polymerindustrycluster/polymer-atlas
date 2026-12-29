"""measure.py PAUSE PART: read 40 archived pages with PAUSE seconds between them, print when archive.org refuses and when it answers again."""
import sys, time
sys.path.insert(0, "scripts"); import check_evidence_binding as gate
pause, part = int(sys.argv[1]), int(sys.argv[2]); t0 = time.time(); bad = 0
for n, url in enumerate(open("tasks/archive-pace-2026-12-29/urls.txt").read().split()[part * 40:part * 40 + 40], 1):
    for wait in (0, 60, 60, 120, 240):
        time.sleep(wait); t = time.time()
        try: got = f"ok {len(gate.fetch_url(url))}"; break
        except Exception as e: got = f"{type(e).__name__} {e}"; bad += 1; print(n, round(t - t0), round(time.time() - t, 1), got, flush=True)
    print(n, round(t - t0), round(time.time() - t, 1), got, flush=True); time.sleep(pause)
print("pause", pause, "refusals", bad, "seconds", round(time.time() - t0))
