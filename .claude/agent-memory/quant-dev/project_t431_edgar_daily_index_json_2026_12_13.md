---
name: t431-edgar-daily-index-json
description: T-431 (2026-12-13) — SEC ended the daily FORM index after 2026-12-04; the 8-K feed and Form 4 archive now read index.YYYYMMDD.json first; JSON shape, identity tricks, the 15-bday self-heal, vintage semantics, and the interpreter dropping late filings
metadata:
  type: project
---

SEC published `form.YYYYMMDD.idx` for the last time on 2026-12-04 (the one day both it and the new
`index.YYYYMMDD.json` exist). From 12-07 the QTR folder holds only `company.*.idx` + `index.*.json`
(master/crawler/sitemap gone too). A missing object answers **HTTP 403 AccessDenied** — SEC's storage
answer, not a block. The old readers swallowed it in `except Exception: continue`, so both archives
went blind silently from 12-07 until T-431.

**Why:** both consumers in the alt-data archiver (Read/Edit only — see [[privacy-files-and-transport-locks]])
read only the form file. Built on branch `t431-edgar-index-json` (unmerged when written).

**How to apply / what's non-obvious:**
- JSON = a list of `{cik, companyName, formType, dateFiled (YYYYMMDD), fileName edgar/data/<cik>/<acc>.txt, url}`,
  sorted by CIK. The form file's company column is 60 chars wide (long names CUT; 1 of 1,085 Form 4 rows on
  12-04), so cut the JSON name to 60 + collapse whitespace, or the same filer gets two spellings.
- Exact frame identity across two sources: build both through ONE constructor from `.to_numpy()` object
  arrays and a canonical order (`np.lexsort((file_name, pd.to_numeric(cik)))`) — the form file lists by
  form/company, the JSON by CIK. `pd.testing.assert_frame_equal` then passes unsorted.
- Off-date rows exist in both (18 in the 12-04 form file, 75 in the 12-07 JSON: EFFECT, DRS, ATS-N, MA-I);
  none were 8-K or Form 4. On 12-04 both agree on (CIK, accession, date) for 8-K 197, 8-K/A 8, 4 1,085.
- Validate in-scope JSON rows (cik `\d{1,10}`, dateFiled `\d{8}`, fileName pattern) and raise → the day
  records "json unusable (ValueError)" and falls to the form file; never ingest a new spelling quietly.
- Self-heal design: ask unheld business days within 15 bdays that fall AFTER the archive's OLDEST held
  day (catches interior holes, not only after the newest), plus receipt-carried "unfinished" days asked
  whatever is held. Backfired first version: subtracting carried days from `held` could empty it, so the
  reach-back asked NOTHING on a truncated first run — keep "pending" a separate input.
- Form 4 `archive_vintage` is LAST-seen (`_append` keeps "last"), never first-seen; 8-K `fetched_at` is
  first-seen. Recovered rows are told apart by `recovered=True` + `index_source`, never back-dated.
- The event interpreter silently drops a recovered filing older than as_of−3d (`run_forward.py:291`
  `_date_floor` → `eightk_feed.py:150` filter): no call, no `stale_file_date` status. The `since`
  docstring (`eightk_feed.py:139`) says exclusive; the code is inclusive.

Related: [[sec-edgar-forward-8k-formats]], [[t412-information-reaches-desks]].
