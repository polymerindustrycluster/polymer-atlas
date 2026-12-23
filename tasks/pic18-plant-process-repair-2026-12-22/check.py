"""Rebuild the repair from its base and compare every file under data/ at HEAD; then plant errors and see each refused."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = "5c5e16258175538b889ac46749261d67981dbbae"
DROP = {"data/evidence_sites_OH.csv": b"EVD-484640,", "data/archive_links.csv": b"EVD-484640,",
        "data/value_basis.csv": b"sites,SITE-001570,processes,coating_formulation,"}
SITES = "data/sites_OH.csv"


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True).stdout


def tree(ref):
    return {p.split("\t")[1]: p.split()[2] for p in git("ls-tree", "-r", ref, "--", "data/").decode().splitlines()}


def expected():
    out = {}
    for path, prefix in DROP.items():
        lines = git("show", f"{BASE}:{path}").splitlines(keepends=True)
        out[path] = b"".join(x for x in lines if not x.startswith(prefix))
        assert len(lines) - sum(not x.startswith(prefix) for x in lines) == 1, path
    lines = git("show", f"{BASE}:{SITES}").splitlines(keepends=True)
    at = [i for i, x in enumerate(lines) if x.startswith(b"SITE-001570,")]
    assert len(at) == 1 and lines[at[0]].count(b",medium,coating_formulation,") == 1
    lines[at[0]] = lines[at[0]].replace(b",medium,coating_formulation,", b",medium,,")
    out[SITES] = b"".join(lines)
    return out


def problems(want, base, head, blobs):
    bad = [p for p in sorted(set(base) | set(head)) if p not in want and base.get(p) != head.get(p)]
    return bad + [p for p in want if blobs[p] != want[p]]


def main():
    want, base, head = expected(), tree(BASE), tree("HEAD")
    blobs = {p: git("show", f"HEAD:{p}") for p in want}
    bad = problems(want, base, head, blobs)
    assert not bad, f"differs from the rebuild: {bad}"
    original = {p: git("show", f"{BASE}:{p}") for p in want}
    plants = [(f"{p} not repaired", head, {**blobs, p: original[p]}) for p in want]
    plants.append(("a neighbour row lost", head, {**blobs, SITES: b"".join(blobs[SITES].splitlines(keepends=True)[:-1])}))
    plants.append(("another data file changed", {**head, "data/people.csv": "0" * 40}, blobs))
    plants.append(("a data file missing", {k: v for k, v in head.items() if k != "data/people.csv"}, blobs))
    missed = [name for name, h, b in plants if not problems(want, base, h, b)]
    assert not missed, f"planted errors passed: {missed}"
    print(f"PASS: {len(head)} data files compared, 4 changed as planned; {len(plants)} planted errors refused")


main()
