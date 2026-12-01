# PIC-18 distributor line offers

Built by: Codex GPT-6.2 Sol

Claimed by `atlas-p2-linecards-scale` under the December 1 13:31 owner ruling. The first user is the Atlas controller. Check use by 2026-12-20.

This packet uses distributor-owned line cards. Each admitted pair has two independent readers and a Wayback `id_` witness whose decoded bytes are pinned by SHA-256. Producer names match a unique exact held legal or trade name to receive an ID. The packet carries other names as quoted. The observation date comes from the pinned capture timestamp. Four offer IDs and their paired evidence IDs, at allocation offsets 1, 7, 8 and 11, are reserved unused gaps after round 1. Retained IDs keep their original allocations.

`RULING_READS.csv` carries every pilot and scale reading for each admitted pair, with the family, verdict, named lines and quote from the reader output. `ADMITTED.csv` binds the material, producer, date and any territory to the source excerpt. `CLAIMS_CHECKED.csv` and `BASIS.csv` record which field the evidence supports. `HELD.csv` records the missing controls and other holds. `MEASUREMENT.md` gives the screening and call counts.

Run `python3 -I tasks/pic18-linecards-2026-12-01/check.py`. It fetches every distinct pinned Wayback `id_` URL into temporary storage and compares the SHA-256 of the decoded bytes before replay. It checks 11 planted defects, including a mismatch in the fetched bytes.
