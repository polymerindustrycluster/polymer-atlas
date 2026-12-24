# Audit record: plant sizes from OSHA filings that name the company

Label: claude-code company-name-sizes-2026-12-24
Result: PASS
Sample: all 153 sizes. 152 were read in both rounds of review, and SITE-016002 in the second only.
Reviewers: Claude (Anthropic), six separate reviewer sessions, December 24, 2026. No reviewer from another model family has read this batch.

Round one read 266 sizes and refused eight. Round two read the 186 that remained after fixes and refused three. The builder was fixed again, which left 153. The last
fixes added no size and changed none, and no reviewer refused any of the 153. No reviewer has read the last code changes, only the sizes they kept.

The reviewers matched every cited filing to OSHA's file and searched the ten filing years by house number, company name and tax number. They searched the web for the
plants that looked odd, not for every plant, so a recent closure or sale could have been missed.
