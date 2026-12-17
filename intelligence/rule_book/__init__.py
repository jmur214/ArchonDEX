"""The rule book — a plain, fixed stock-picking rule that runs BESIDE the PM desk.

Built 2026-12-07 on the owner's word (audit proposal 2,
docs/Audit/what_are_we_missing_audit_2026-12-03.md). It is the PM desk's CONTROL: the
same S&P 500 list, the same number of names, the same record against SPY, and no model.
Without it, a year from now nobody can tell whether the AI picker beat a simple rule or
rode the same stocks. Pre-registration: docs/Sources/prereg_rule_book_control_2026-12-07.md.

It files the same ``portfolio_call/v1`` the desk files, so the desk's record
(``pm_book.replay``) and order builder (``PMConstructor``) read it unchanged.
No account trades it. Its monthly call is filed by the PM desk's daily step (T-450), switched off.
"""
