# Two small fixes the owner chose on 2026-12-26

- **Permit links.** Ohio EPA moved its document portal. Seven rows of `data/site_capabilities.csv` (CAP-001607 to CAP-001613) now use the new address with the same
  document numbers. Twelve evidence rows keep the old address, because an evidence row records what it cited and is never edited. Plant and company pages
  now open the new address for those too. On 2026-12-26 all 16 documents opened as PDFs at the new address.
- **Trade name.** ORG-001003 had one trade name, which held a person's name. The cell is now blank. No evidence row rested on it. The same text stays in six older
  task files copied from public OSHA and EPA records, and in git history.

`python3 -B check.py` rebuilds both data files from the base and refuses five planted errors.
