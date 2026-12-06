#!/usr/bin/env python3
"""cut.py [--check] -- owner ruling 2026-12-05 "Cut the address in place (Recommended)" (DECISIONS.md).

In every data/evidence_*.csv, replace each email address whose local part is not a role word (ROLE) with
"[email removed]" and change nothing else: same rows, same columns, same order, same quoting style as csv.writer gives.
--check makes no change and exits 1 if any non-role address is left. Prints counts and path:line only, never values.
An address outside ROLE is treated as an individual's: cutting a role address by mistake loses nothing AGENTS.md
section 6 protects; leaving an individual's address publishes it."""
import csv, glob, io, re, sys

EM = re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_`{|}~-])[A-Za-z0-9.!#$%&'*+=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])")  # a whole address, as the binding gate's EMAIL_TEXT
ROLE = {"info", "sales", "contact", "contactus", "office", "admin", "hello", "support", "service", "services", "orders",
        "order", "customerservice", "custserv", "inquiries", "inquiry", "enquiries", "marketing", "hr", "careers", "jobs",
        "webmaster", "press", "media", "quotes", "quote", "rfq", "purchasing", "accounting", "billing", "help", "general",
        "mail", "team", "privacy", "legal", "investors", "news", "events", "membership", "customercare", "reception"}
CUT = "[email removed]"
is_role = lambda e: e.split("@")[0].lower() in ROLE
check = "--check" in sys.argv
left, cut_rows, cut_n = [], 0, 0
for path in sorted(glob.glob("data/evidence_*.csv")):
    raw = open(path, newline="", encoding="utf-8").read()
    rows = list(csv.reader(io.StringIO(raw)))
    changed = False
    for i, row in enumerate(rows[1:], 2):
        new = [EM.sub(lambda m: m.group() if is_role(m.group()) else CUT, c) for c in row]
        n = sum(1 for c in row for m in EM.finditer(c) if not is_role(m.group()))
        if n:
            left.append(f"{path}:{i}")
            cut_n += n
            cut_rows += 1
            if not check:
                rows[i - 1] = new
                changed = True
    if changed:
        out = io.StringIO(); csv.writer(out, lineterminator="\r\n" if "\r\n" in raw else "\n").writerows(rows)
        open(path, "w", newline="", encoding="utf-8").write(out.getvalue())
if check:
    print(f"non-role email addresses left: {cut_n} in {cut_rows} rows"); [print("  " + x) for x in left]
    sys.exit(1 if left else 0)
print(f"cut {cut_n} addresses in {cut_rows} rows")
