---
name: project-t452-fred-api-route
description: T-452 — both FRED pulls in the alt-data archive read the keyed API when FRED_API_KEY is set; branch t452-fred-api-route unmerged; cloud job defs lack the key (owner decision); patterns that made the key-safety proof work
metadata:
  type: project
---

Built 2026-12-21 on branch `t452-fred-api-route` (a8afb05f + follow-ups), unmerged. Route = key in the
environment → API, else keyless CSV; no fallback either way; lines name the route ("FRED API route" /
"keyless CSV route, no FRED_API_KEY"). Shared row check `_fred_observations_frame` keeps the parquet
schema identical (Arrow schema equal on a real-data writer run into scratch). The `__main__` block calls
`core.env.load_local_env()` — the launchd wrapper does not source .env, and main() must not load it (tests
and the cloud pulse call main/pulls).

**Why:** the CDN block ([[fred-api-and-csv-block]]); the rate path feeds the analysts' rate context,
forecast scorer and thesis book. **How to apply:** the cloud pulse stays on the failing CSV route until
the owner adds FRED_API_KEY to the job definitions — do not "fix" that in code.

Patterns that worked (keep):
- Build the redacted exception OUTSIDE the `except` block (capture a string inside, `raise` after):
  `raise X from None` still leaves `__context__` pointing at the URL-bearing error. Test asserts
  `__context__ is None` and a `from e` mutation was caught.
- Testing "no redirect followed" through urllib's REAL opener chain without sockets: patch
  `urllib.request.HTTPSHandler.https_open` to return `urllib.response.addinfourl(BytesIO, Message, url,
  code)` and set `resp.msg`; the default handler would follow it (a second https_open), so the test bites.
- Mutation harness in a `git archive` copy under `sandbox-exec -p '(version 1)(allow default)(deny
  network-outbound (remote ip))'`: pytest runs fine there; 10/10 mutations caught.
- Slip to avoid: `assert not edge.seen` printed (url, UA) tuples on a mutation run — assert on counts or
  URLs only near any User-Agent capture.

Independent review (same day, APPROVE WITH REQUIRED FIXES) found three things my 10/10 mutations missed:
- **Cut-then-redact leaks a piece of the secret.** Every `[:N]` on served text (error_message 160, count /
  date / value 20) ran BEFORE the whole-key replace, so the key's head survived. Rule: redact, THEN cut
  (`_fred_snip`), plus a backstop that redacts any 8+ run of the key, plus redact the whole line on exit.
- **No test watched stdout/stderr/logs**, so planted `print(url)` / `logging.warning(url)` passed. A
  fixture now watches them. TRAP: `caplog.text` read in a fixture TEARDOWN holds only the teardown
  phase's records — use `caplog.get_records("setup"/"call"/"teardown")`. My first watch missed the
  logging plant for exactly this reason; a plant run found it.
- **A repeated page passed the count check** (server ignoring `offset`): count adds up, `_append` dedups
  the loss away. Dates must ascend strictly within and across pages.
Lesson: my mutations attacked the code I wrote; the reviewer attacked the CHANNELS (output, logs, cut
sites, a lying server). Plant leaks into every channel a secret could take, not just the code paths.
