# tests/fixtures

Real artifacts pulled from the live system, vendored so tests lock against what
the machine actually produces rather than against a hand-written idea of it.

- `agentic_note_2026-09-15.json` — one real agentic analyst note, from
  `s3://archondex-results-407539788432/paper_state/data/intel/analyst_notes_agentic/note_2026-09-15.json`.
  Used by `test_agentic_shadow_book_t355.py`. Its value is precisely that it was
  NOT written by a test author: a synthetic stand-in for this note passed the
  eye and failed `validate_note` with 10 errors, which is how a fixture quietly
  stops testing the real thing. No secrets (model ids, prompt hashes, token
  counts).
- `edges_registry_snapshot_2026_10_22.yml` — the real `data/governor/edges.yml`
  (218 rows, 59,244 bytes, sha256 `edf1ffaf…4380`) as it stood when the
  edges.yml single-writer unit cut over (2026-10-22). Used by
  `test_edge_registry_single_writer.py`: the byte-level migration lock (the one
  canonical serialiser, every writer and a sync all reproduce these bytes
  exactly) and the pure-import lock's "healthy registry" case. A hand-written
  registry would not carry the real file's key order, params and extras.
- `t419/event_replies_2026_11.json` — three real replies of the live event
  interpreter (2026-11-25 and 11-27), from the cloud raw-reply archive
  `paper_state/data/intel/llm_raw/raw_event_calls_2026-11.jsonl`. Used by
  `test_t419_event_reply_fence.py`. `response` is byte-for-byte what the model
  returned — valid JSON inside one markdown fence, the shape all 109 archived
  replies had and the bare `json.loads` rejected. All three are replies
  `event_call/v2` must refuse: a "within ±3%" statement on a one-sided resolver,
  an invented resolver type, a null price level. Model replies only: no filing
  text is stored.
- `t419/event_replies_v2_2026_11_30.json` — two real replies written under the
  FIRST text of the `event_interpreter/v2` prompt, from the bounded live smoke
  of 2026-11-30 (ten paid calls into a scratch directory, never the forward
  ledger). Used by `test_t419_event_resolver_contract.py`. Both are still
  fenced, and every statement is its resolver's own sentence. Since the text
  was revised (before first use) one of the two is refused: its three windows
  open on the filing date, three days before the call. The file's bytes are as
  first vendored; its own `_about` line predates the revision.
- `t419/event_replies_v2_revised_2026_11_30.json` — two real replies written
  under the REVISED text of the same prompt, from its own bounded live smoke
  the same day (ten paid calls, a scratch directory). Used by
  `test_t419_event_resolver_contract.py`. Every window opens on the call date;
  one prediction is measured against a sector fund (XLU) from the declared
  benchmark list.
- `t419/analyst_replies_long_reason.json` — two real analyst replies from the
  same archive (`agentic_raw_2026-11-27.json`, `raw_2026-11-10.json`), each
  rejected whole by the old 300-character cap on `no_action_reason` (461 and
  333 characters). Used by `test_t419_no_action_reason_limit.py`. `response` is
  byte-for-byte what the model returned, including the agentic arm's prose
  before its JSON.
