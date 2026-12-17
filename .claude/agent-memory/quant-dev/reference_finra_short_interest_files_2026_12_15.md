---
name: finra-short-interest-files
description: FINRA short-interest CDN quirks - settlement rule, first-Monday landing, 403 AccessDenied = missing, quoted fields since 2026-09-15, ticker NA
metadata:
  type: reference
---

FINRA short-interest files on cdn.finra.org, measured 2026-12-15 by asking for every calendar day 2020-12-01..2026-12-15 (144 files, 2,062 refusals, no mismatch with the rule).

- Settlement dates: mid-month = the 15th or the NYSE session before it; month-end = last NYSE session. `core/finra_calendar.py` holds it, locked by a fixture.
- The published date is the 7th business day after settlement, but the file APPEARS on the first Monday strictly after that (about 10:00-11:00 UTC). That Monday rule is observed (74 of 81), not promised.
- A file that does not exist answers HTTP 403 with `<Code>AccessDenied</Code>`; any other 4xx is a refusal. Same shape as SEC's index.
- From the 2026-09-15 file on, fields are QUOTED; earlier ones are bare.
- Ticker "NA" (Nano Labs) becomes null under pandas defaults: read with `keep_default_na=False`. 8 old archive rows carry the null.

**How to apply:** ask by calendar, never by "15th or month-end" arithmetic; see [[t432-t433-feed-holes-and-watch]].
