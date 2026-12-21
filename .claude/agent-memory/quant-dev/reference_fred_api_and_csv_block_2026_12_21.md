---
name: fred-api-and-csv-block
description: FRED fredgraph.csv refused (403) to every scripted client since 2026-12-18 PM; the keyed API serves byte-identical values; API quirks (".", count, 100k limit, 3-yr OAS window); key-in-query leaks through urllib/requests errors
metadata:
  type: reference
---

**CSV route dead for scripts (2026-12-18 PM on):** `fred.stlouisfed.org/graph/fredgraph.csv` answers
403 Access Denied (Akamai) to urllib's name and curl, laptop and AWS; web pages still load. Still 403 on
2026-12-21. Do not try other User-Agents/headers against it (that is evading a block — brief rule).

**The API (`api.stlouisfed.org/fred/series/observations`, key = FRED_API_KEY in .env):**
- values identical to what the CSV archived: 21,358 overlapping dates over DFEDTARL/U, EFFR,
  BAMLH0A0HYM2, BAMLC0A4CBBB, 0 differences (T-452 real-input check, 2026-12-21);
- no-print day is `"."` (CSV used blank); `count` counts the "." rows too; `limit` max 100,000
  (longest series here, EFFR daily from 2000, is ~6.6k: one page);
- ICE OAS series via the API are the same ~3-year rolling window (from 2023-12-22 on 12-21);
- a bad series id is HTTP 400 with JSON `error_message` ("Bad Request. The series does not exist.") that
  does not echo the key; the response carries no series id, so "is this the series asked for" cannot be
  checked from the body (the CSV header could) — completeness is checked against `count` instead.

**The key rides in the query string**, so: `requests.ConnectionError` text contains the full path +
query (verified with a fake key against 127.0.0.1:9) — `engines/data_manager/macro_data.py` logs and
re-raises `{exc}` and so would print the real key on a connection failure (reported in T-452, not fixed).
urllib's HTTPError `str()` does not hold the URL but `.url`/`.filename` do, and urlopen follows redirects
carrying the query. See [[project-t452-fred-api-route]].
