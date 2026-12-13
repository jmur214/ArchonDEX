---
name: t431-edgar-daily-index-json
description: T-431 (2026-12-13) — SEC ended the daily FORM index after 2026-12-04; the 8-K feed and Form 4 archive now read index.YYYYMMDD.json first; JSON shape, identity tricks, the 15-bday self-heal, vintage semantics, 403 missing-vs-REFUSED, off-day and closure rules, and the interpreter dropping late filings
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

Round 2 (fresh-context review, six MINOR findings, all fixed on the branch):
- A 403 is two things: S3 `AccessDenied` body = missing object; any other 403 (the Archives host's
  "Undeclared Automated Tool" page) = SEC REFUSED the client. Read the error body (bounded bytes AND
  time, read1 loop — the HTTPError fp is outside sec_http's deadline) and record only a FIXED label;
  refusal pages can echo request data. The real missing-object body text was never seen from here.
- Off-day rule: a body with < half of ALL rows dated the day asked is unusable. Real files: form 12-04
  99.5 %, JSON 12-04 100 %, JSON 12-07 98.2 % on-day — the rule has wide margin.
- Closure rule: every source "missing" + a later day served in the same run = not published by SEC,
  recorded in a receipt (Form 4 got one) and skipped by the reach-back. It re-labels a fake's
  "missing day between two served days" — test holes must be TRANSIENT failures now.
- The reviewer's surviving mutants were all unlocked branches (Form 4 time cap, carry prune, window
  LOUD), and the prune hid a real bug: it kept the day just past the reach while the line said "asked
  again". Lock every cap/prune/LOUD branch with its own test when it is written.
- Test recipes: a fake clock = `monkeypatch.setattr(mod, "time", SimpleNamespace(monotonic=..., sleep=...))`;
  a real 403 through urllib = stub `urllib.request.HTTPSHandler.https_open` to return a BytesIO subclass
  with code/msg/info() — urllib's own error processor raises the HTTPError carrying that body.

Related: [[sec-edgar-forward-8k-formats]], [[t412-information-reaches-desks]].
