# Two small fixes the owner chose on 2026-12-26

- **Permit links.** Ohio EPA moved its document portal. Seven rows of `data/site_capabilities.csv` (CAP-001607 to CAP-001613) now use the new address with the same
  document numbers. Twelve evidence rows keep the old address: they record what they cited, and the merge check refuses them if edited. Plant and company
  pages show ten of those links and now open the new address. The other two sit in the notes of EVD-483000 and EVD-483001, which no page shows. On 2026-12-26 all 16 documents opened as PDFs at the new address.
- **Trade name.** The one trade name of ORG-001003 was "OPC" with a person's name in brackets. The cell now says "OPC". The name stays because the OSHA filing
  behind the plant's street (EVD-484695) uses it, and the merge check must still match that row to the company. The old text stays in six older task files
  copied from public OSHA and EPA records, and in git history.

`python3 -B check.py` rebuilds both data files from the base and refuses seven planted errors. It also confirms that EVD-484695 still passes the merge check's tests.
