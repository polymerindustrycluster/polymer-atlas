# Acquisition record

Adds `docs/ACQUISITION.md`, the durable record of how the Atlas finds, proves and captures websites, addresses and pages,
with a log of past experiments and their yields. No file under `data/` changes.

First user: the owner and the model families brainstorming what the stack lacks. Non-use review 2026-12-24.

Check: `python3 tasks/acquisition-record-2026-11-24/check.py`. It reads the experiments-log table by GitHub's table rules (a
separator line under the header, rows to the first blank line, outer pipes optional) and fails on a table it cannot
read that way, a row without a valid ISO date, a link in the `Where` cell, on a folder or file that does not exist inside the repo, on a controller packet name it does not know,
and on a thread id, local path or spend figure in the page. It cannot open a packet outside the repo or tell which row a
packet belongs to, and says so in its output. It injects each defect first and asserts it is caught.
