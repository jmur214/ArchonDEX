"""The PM desk — a model that runs a concentrated long-only stock book on paper.

Built 2026-12-07 on the owner's word, after the 2026-12-03 audit
(docs/Audit/what_are_we_missing_audit_2026-12-03.md, F3): the existing AI track
answers three index questions a day on a small model and may tilt three ETFs, so it
is not a test of whether a strong model with a trader's inputs can pick stocks.
This desk is that test.

`[NN-AI-GATE]`: this is EXPLORATION on a separate track — forward-only, paper-only,
and nothing here is wired into the engines or the real-money path. It is held to a
scorecard written before its first call (docs/Sources/prereg_pm_desk_scorecard_2026-12-07.md).

Modules
  pm_schema    `portfolio_call/v1` — what the model must hand back, validated
  pm_tools     the read-only tools it investigates with (prices, fundamentals,
               filings, news, rates, its own record)
  pm_book      the record: what the calls would have earned against SPY, the
               rule-based stops, and what is held now
  pm_adapter   the model transport (raw REST tool loop)
  pm_service   one governed call: budget check → bundle → tools → validate → file
"""
