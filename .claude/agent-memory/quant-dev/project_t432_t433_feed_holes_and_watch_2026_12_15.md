---
name: t432-t433-feed-holes-and-watch
description: T-432 short interest by settlement date + T-433 daily feed watch email - design choices, why, and the traps met building them
metadata:
  type: project
---

T-432 (branch `t432-short-interest-calendar`) replaces the old short-interest puller in the CLOUD run only. T-433 (branch `t433-dark-feed-alert`, stacked) is a laptop step in `scripts/run_director_pass.sh` that emails the owner once per new feed fault.

**Why:** the freshness gate reads only the newest date, so 2026-08-14 was missing four months unseen; and the heartbeat said FAILED for four days in December to a file nobody reads.

**How to apply:**
- The laptop wrapper still runs the OLD puller on purpose: it re-writes the newest file every evening and would erase `archive_vintage`/`recovered`. Do not "unify" without merging the two writers.
- A new row in `_FEED_HEALTH` needs a calendar in `feed_watch_rules.CHECKS`; a test fails otherwise.
- Calendars differ: EDGAR and the Fed = federal business days (open on Good Friday and the day after Thanksgiving); Reg SHO = NYSE sessions; FTD = both; snapshots = days the cloud really ran, read from run-stamped feeds.
- Fault identity is the hard part: the id must not contain counts or dates that move; a dark feed that returns leaves a hole that must match the old record by shared days; `since` must be carried or the reminder says "since today".
- Only the archive may declare an archive fault cleared; a blind source keeps faults open.
- State moves only after the publish succeeded (`--commit`), so a failed email is retried.
- Replaying past mornings from the cloud's alert logs gave 9 emails for 2026-11-24..12-16, all real; on the SEC outage it would have written on 12-09, the first morning after.
- Declared exceptions expire: account 2 on 2027-01-29, the cash_rate channel on 2027-03-31.
