# Archive the web pages behind 4,883 confirmed facts

Built by: Claude (Anthropic)

First user: the repo owner, who runs this on a laptop. Check use on 2027-01-24.

A fact that cites a web page can only go into the Atlas with a public archive copy of that page
([SCHEMA section 4.22](../../docs/SCHEMA.md), validator V-66). The cloud machine that read these pages cannot reach the Wayback Machine.
This folder lets a machine that can reach it do that one step. **Nothing here changes `data/`.**

## What it does

`capture.py` reads a waiting list. For each page it:

1. looks for a copy already in the Wayback Machine that is recent enough to count and holds every quote we need;
2. if there is none, asks the archive to save the page, signed in with your archive.org keys;
3. opens the copy and tests the quotes with the merge gate's own text reader;
4. writes the answer to `captures/<list name>/captures.csv`.

It never sends the archive an address with a query string, a personal account address, or anything with an email in it. It names no
person and no project. It reads your keys from environment variables, sends them only to the archive's save service, and never
prints or writes them.

## Run it

You need Python 3.11 or newer. There is nothing to install.

Get the two keys at <https://archive.org/account/s3.php>. This reads them without showing them or leaving them in your shell history:

```bash
read -rs ARCHIVE_ORG_ACCESS_KEY && export ARCHIVE_ORG_ACCESS_KEY
```

```bash
read -rs ARCHIVE_ORG_SECRET_KEY && export ARCHIVE_ORG_SECRET_KEY
```

The repo's notes do not record which variable names earlier runs used. If yours have other names, add `--key-vars NAME1 NAME2`.

Try five pages first:

```bash
python3 tasks/archive-kit-2026-12-25/capture.py tasks/archive-kit-2026-12-25/waiting/1-processes.csv --limit 5
```

Then the whole list. Run the same command for each list, in number order:

```bash
python3 tasks/archive-kit-2026-12-25/capture.py tasks/archive-kit-2026-12-25/waiting/1-processes.csv
```

Press Ctrl-C to stop. Run the same command to carry on: finished pages are skipped, and an open save is picked up once
the archive has given it a number. If you stop in the few seconds before that, the page may be saved twice, which does no harm. If the
archive keeps asking us to slow down, the script stops and says so. Wait a few hours and run it again.

### Unattended mode & reusing `data/archive_links.csv`

By default, `capture.py` pre-seeds known snapshots from `data/archive_links.csv` when present (matching by `same_page()` inside the two-year window minus the 60-day margin) before querying Wayback CDX or Save Page Now — skipping redundant lookups on ~254 waiting URLs (435 facts across Lists 1–11) while still replaying each snapshot and checking every quote through `check_evidence_binding.capture_text()`. Pass `--no-archive-links` to disable pre-seeding, or `--archive-links PATH` to require a specific CSV (a missing explicit path exits with an error).

To run all eleven lists hands-off on a laptop or NAS across Wayback rate-limit cooldowns:

```bash
python3 tasks/archive-kit-2026-12-25/capture.py --daemon --cooldown-minutes 60 --max-page-attempts 3 \
  tasks/archive-kit-2026-12-25/waiting/{1-processes,2-materials,3-markets,4-certifications,5-websites,6-owners,7-founding-years,8-researchers,9-company-fixes,10-new-source-plants,11-websites-every-state}.csv
```

In `--daemon` mode, each cycle runs untried pages across all lists before retrying pages that failed in an earlier cycle, so failing pages at the head of list 1 never starve later pages or lists. Each page is capped at `--max-page-attempts` (default `3`, including held pages under `--retry-held`); once a page hits the cap, the daemon skips it for the rest of the run and exits `0` cleanly when no eligible pages remain. `--limit` applies across the entire daemon run rather than resetting each cycle, and a server `Retry-After` longer than `--cooldown-minutes` extends the sleep to match. Fatal stops (Ctrl-C, bad keys, or write errors) still exit immediately without retrying.

## The lists

| List | Facts | Companies | Pages | Pages not on an earlier list | Estimated time |
|---|---:|---:|---:|---:|---|
| `1-processes` | 566 | 317 | 402 | 402 | 35 min to 1 h 40 min |
| `2-materials` | 797 | 391 | 466 | 385 | 30 min to 1 h 40 min |
| `3-markets` | 1,252 | 562 | 661 | 506 | 40 min to 2 h 10 min |
| `4-certifications` | 199 | 150 | 156 | 107 | 10 to 30 min |
| `5-websites` | 4 | 4 | 4 | 4 | 1 min |
| `6-owners` | 271 | 270 | 271 | 225 | 20 min to 1 h |
| `7-founding-years` | 719 | 719 | 719 | 527 | 45 min to 2 h 15 min |
| **First seven** | **3,808** | | | **2,156** | **3 to 9 hours** |
| `8-researchers` | 731 | 245 people | 303 | 303 | 25 min to 1 h 20 min |
| `9-company-fixes` | 91 | 65 | 69 | 69 | 5 to 20 min |
| `10-new-source-plants` | 199 | 92 plants, 6 others | 137 | 136 | 10 to 35 min |
| `11-websites-every-state` | 54 | 54 | 54 | 54 | 5 to 15 min |
| **All eleven** | **4,883** | | | **2,718** | **4 to 11 hours** |

The owner added lists `8` to `11` on December 25, 2026. Lists `1` to `7` did not change, so a run already under way can take them in by merging
`main` into its branch.

The times are estimates, not measurements. The low end is one index lookup every 5 seconds, when a good copy exists already. The high
end adds a new save for every page, at about a minute each, four at once. The archive publishes a limit of 12 saves at once and 100,000
a day for a signed-in user ([copy of its API notes](https://gist.github.com/regstuff/82e690db2f1d91ba59f6681c1abad6cf)), and no
per-minute figure. An earlier run here was told to slow down after about 100 lookups (`docs/ACQUISITION.md`), so it can take longer.

## What is on a list

Each fact was read by Claude and confirmed by an OpenAI reader. It is on a list only if a missing archive copy is the one known thing
in its way: the company is active, the field is empty, the fact is about the company itself, and the page is on the website the Atlas
holds. `2` to `7` come from the packets in pull requests 710, 713 and 714, by [make_lists.py](make_lists.py). `1-processes` comes from the
same packets after a second fetch of every page on December 25.

Left out, by first reason met:

| Reason | Processes | Materials | Markets | Certifications | Websites | Owners | Years |
|---|---:|---:|---:|---:|---:|---:|---:|
| Field already filled | 406 | 313 | 175 | 10 |  | 136 | 3 |
| About one plant or a parent group | 249 | 119 | 164 | 102 |  |  |  |
| Company record holds no website | 63 | 111 | 193 | 23 |  | 44 | 118 |
| Open question about the company record | 72 | 85 | 129 | 23 |  | 46 | 109 |
| Page changed between two readings | 275 |  |  |  |  |  |  |
| Year worded only as 'since' or without a founding word |  |  |  |  |  |  | 242 |
| No Ohio headquarters or plant on record |  |  |  |  | 224 |  |  |
| Page not on the website the Atlas holds | 2 | 32 | 43 | 7 |  | 7 | 19 |
| Standard named without its edition (SCHEMA R12) |  |  |  | 96 |  |  |  |
| Quote does not show the immediate parent |  |  |  |  |  | 34 |  |
| Quote under 20 characters |  |  |  |  | 6 | 1 | 23 |
| Founding year of an earlier company or name |  |  |  |  |  |  | 28 |
| Quote lacks the company's name or an Ohio place |  |  |  |  | 11 |  |  |
| Product approval, not a company certificate |  |  |  | 10 |  |  |  |
| Quote does not state the year |  |  |  |  |  |  | 8 |
| Page address has a query string |  | 1 | 2 |  |  | 1 | 3 |
| Company not active |  | 3 |  |  | 3 | 1 | 1 |
| Other | 3 |  |  | 1 |  |  |  |
| **Total left out** | **1,070** | **664** | **706** | **272** | **244** | **270** | **554** |

For processes, "field already filled" also counts inactive companies. "Page changed between two readings" (275) covers pages whose bytes
differ from visit to visit. An archive copy would settle those too, so they are the next list to add. "Other" is one page that refused
us, one fact held by an earlier batch, one quote that names another company, and one ownership status that is not a certificate.

### Lists 8 to 11

[make_extra_lists.py](make_extra_lists.py) builds them from confirmed facts, and applies the script's own address test and the gate's 20-character minimum.
When a quote is too short, it is widened with the words printed beside it on the page the readers saw. No quote holds an email, a phone number or a home address.

- `8-researchers`: 243 people to add and 2 who moved, with their job, institution and polymer topic. All are on public institution or lab pages. Of 254 people read, 11 are left out: 1 is held by
  the readers, 8 have a needed page whose address has a query string, and 2 have a quote that is too short. Of 4 moves, 1 is left out for its address and 1 because the Atlas has no record for the new institution.
- `9-company-fixes`: corrections to headquarters, owners, names, websites and descriptions. One of 92 is left out for its address.
- `10-new-source-plants`: 92 new plants that rest on web pages, and 6 plants with a status finding. It is a copy of `capture.csv` in pull request 723 at `5b0fdf39`, so its record IDs are that packet's. One notice on
  Indiana's state site is left out, because the state bars reuse. No row rests on a source we may only use as a lead (owner ruling, December 25, 2026).
- `11-websites-every-state`: the owner ruled on December 25, 2026 that a website may be recorded for a company in any state, under the same proof. Of 224 waiting websites, 54 show a name the Atlas holds
  next to a town and state it holds. The other 170 stay in `waiting/later/`: 124 do not show both within 320 characters, and 46 belong to companies with an open question. These land only after the pull request
  that changes the website rule.

The readers confirmed each claim against its whole page, and one quote can show less than its claim says. The model that lands a fact must find a quote on the same
page that shows all of it, or cut the claim to what the quote shows. Two known cases: `NSP-064` (the quote names the machines, not the resins) and `ORG-000201` (it does not say who owns the product line).

"Left out" does not mean false. Three lists in `waiting/later/` are **not to be run yet**:

- `company-record-in-question.csv`: 392 facts on 179 companies whose Atlas record looks wrong. Fix the records first.
- `websites-need-owner-ruling.csv`: 170 websites the ruling did not settle, for the two reasons above.
- `websites-need-a-fuller-quote.csv`: 11 websites whose quote lacks the company's name or an Ohio place.

The tests for certifications, owners and founding years are pattern matches on the quote. The person or model that lands a fact still
reads it.

## What comes back

One row per fact in `captures.csv`. `result` is `ADMITTED`, `HELD` (with the reason) or `TRY_AGAIN` (run it again).
A list row with no quote gets `COPY_ONLY`: a copy exists, and nothing was tested. An address the script refuses to send is not written here.

| File in the landing pull request | Column | From `captures.csv` |
|---|---|---|
| `data/archive_links.csv` | `archive_ref`, `captured_at` | same names |
| `BINDING_PROOF.csv` | `record_id`, `capture`, `capture_date`, `capture_sha256`, `quote_offset` | same names |

`evidence_id`, `created_by`, `claim_sha256` and the reader columns do not exist until a fact is given its evidence row, so the landing
pull request adds them. `capture_sha256` is the hash of the copy's bytes as archived (the `id_` form), after gzip decoding.
`same_bytes_as_page_read` says if the copy is byte for byte the page the readers saw. "No" is common and harmless: the quote was tested again.

A copy counts if it was made in the two years before the fact's date. The script keeps 60 days clear of that edge, because facts are
dated when they land. When the archive answers a save with an older copy, that copy's own date is recorded (DECISIONS.md, 2026-11-23,
round 21). The bytes of every admitted copy are kept in `build/archive-kit/copies/`, which git ignores, for the private store.

Push the results as branch `agent/claude-code/archive-captures-1225`, holding only the `captures.csv` files. Merging that branch
is not needed: the landing pull requests read it.

## Check it

```bash
python3 tasks/archive-kit-2026-12-25/test_capture.py
```

21 tests run the script against a fake archive on your own machine, in about half a minute. CI does not run them. The script has **not** been
run against the real archive, which is why the first command above stops after five pages.
