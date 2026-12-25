# Polymer researchers and programs at universities outside Ohio

Built by: Claude (Anthropic)

First user: PIC staff or a company looking for a university expert outside Ohio. Check use on 2027-01-25.

**This is a review packet. Nothing here is in `data/` yet.** It covers 151 universities, colleges, institutes and national labs outside Ohio where the Atlas holds few people. Everything comes from their own public pages, read on December 24 and 25, 2026.

| | Found | OpenAI confirmed | Not supported | Wrong |
|---|---:|---:|---:|---:|
| People, at 82 institutions | 287 | 254 | 31 | 2 |
| Programs | 29 | 22 | 7 | 0 |

**Land only the confirmed rows.** They are 254 people at 77 institutions, and 22 programs.

## The two tests for a person (SCHEMA section 4.9)

1. A page of the institution gives a current title: professor of any rank, research professor, or national-lab research staff. Emeritus, adjunct, visiting, postdoctoral and lecturer titles were left out.
2. A page says in words that this person's own research is on polymers, plastics, rubber, polymer composites, hydrogels, polymer membranes or similar.

One Claude reader found each person and a second tried to refute them. OpenAI's model then read both pages again. A script found every quote in the saved pages. The packet holds no email address, phone number or photo.

## Files

- [people.csv](people.csv): one row a person, with a link and quote for each test.
- [programs.csv](programs.csv): degrees, certificates, training, centers and shared labs.
- [institutions.csv](institutions.csv): every institution, the pages read, and the pages that refused. `close_but_left_out` counts people who might qualify but whose pages do not say so plainly.
- [moved.csv](moved.csv): four people the Atlas holds whose institution looks out of date.

## Before landing

- `not supported` usually means one research topic is not on the page, not that the person does no polymer work. Drop the topic and read again.
- `research_topics` mixes the page's words with Atlas terms such as `biomedical_polymers`. Check each against the page and map them to SCHEMA sections 3.1, 3.2 and 3.5 when landing.
- Check that PERSON-000038 in `moved.csv` is the same person before moving the record. The match rests on the name, the field and an Ohio State degree.
- PERSON-001071 has no `shown_at` because the Atlas ID for Rice University was not looked up. Do not move the record until it is.
- Hennepin Technical College (PROG-000078 and PROG-000079): its 2026-2027 catalog shows no plastics program.
- 18 institutions had no page that could be read. That says nothing about them.

## Limits

- Claude wrote the instructions the OpenAI reader followed, and it read our saved text, not the live site.
- Large departments were sampled, so a missing person does not mean there is no one.
