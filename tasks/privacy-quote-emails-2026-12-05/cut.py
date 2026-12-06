#!/usr/bin/env python3
"""cut.py -- owner ruling 2026-12-05 "Cut the address in place (Recommended)" (DECISIONS.md).

In every data/evidence_*.csv, replace each email address that is an individual's with "[email removed]" and change no
other byte. An address is kept when its local part is a role word (ROLE) or a company mailbox found by reading (SHARED).
Works on the raw file text, so quoting, line endings and row order stay as they are: an address holds no comma, quote or
line break, so the whole-address pattern matches the same text in the raw file as in each cell. Run from the repo root.
Prints counts only, never values."""
import glob, re

EM = re.compile(r"(?<![A-Za-z0-9.!#$%&'*+/=?^_`{|}~-])[A-Za-z0-9.!#$%&'*+=?^_`{|}~-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}(?![A-Za-z0-9-])")  # the binding gate's EMAIL_TEXT
ROLE = {"info", "sales", "contact", "contactus", "office", "admin", "hello", "support", "service", "services", "orders",
        "order", "customerservice", "custserv", "inquiries", "inquiry", "enquiries", "marketing", "hr", "careers", "jobs",
        "webmaster", "press", "media", "quotes", "quote", "rfq", "purchasing", "accounting", "billing", "help", "general",
        "mail", "team", "privacy", "legal", "investors", "news", "events", "membership", "customercare", "reception",
        "welcome"}
# company mailboxes that are no role word: a product line's info box, a hiring department, a regional office (Codex #605
# round 1, finding 2; the controller read all 33 and found "welcome" too)
SHARED = {"spraycoreinfo", "talent-acquisition", "runi-us", "info.na"}
CUT = "[email removed]"


def keep(address):
    return address.split("@")[0].lower() in ROLE | SHARED


def cut(text):
    return EM.sub(lambda m: m.group() if keep(m.group()) else CUT, text)


if __name__ == "__main__":
    n = 0
    for path in sorted(glob.glob("data/evidence_*.csv")):
        old = open(path, newline="", encoding="utf-8").read()
        new = cut(old)
        if new != old:
            n += sum(1 for m in EM.finditer(old) if not keep(m.group()))
            open(path, "w", newline="", encoding="utf-8").write(new)
    print(f"cut {n} addresses")
