# tests/test_altdata_archive_t290.py
"""T-2026-07-07-290 d1 — POST-reconcile alt-data archiving folded into the
cloud pulse. Covers the three invariants: fail-open for trading, a zero-
snapshot day flags LOUDLY, and the durable altdata/ S3 prefix.
"""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from paper_trader.cloud_state import (
    CloudState, CloudStateConfig, ALTDATA_DIRS, ALTDATA_PREFIX,
)
from paper_trader.heartbeat import PaperHeartbeat
from paper_trader import altdata_archive as aa


class _Recorder:
    def __init__(self, rc_for=None):
        self.calls = []
        self._rc_for = rc_for or (lambda args: 0)

    def __call__(self, *args):
        self.calls.append(list(args))
        r = type("_R", (), {})()
        r.returncode = self._rc_for(list(args))
        r.stdout = r.stderr = ""
        return r


def _cloud(tmp_path, bucket="archondex-results-test", rc_for=None):
    cfg = CloudStateConfig(bucket=bucket, prefix="paper_state", region="us-east-1")
    cs = CloudState(cfg=cfg, root=str(tmp_path))
    rec = _Recorder(rc_for=rc_for)
    cs._aws = rec  # type: ignore[assignment]
    return cs, rec


def _write_snapshot(root: Path, rel: str, snap_date: str, n: int) -> None:
    p = root / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    pd.DataFrame({"snap_date": [snap_date] * n,
                  "ticker": [f"T{i}" for i in range(n)]}).to_parquet(p, index=False)


# ===================================================================== #
# CloudState altdata/ prefix
# ===================================================================== #
class TestAltdataPrefix:
    def test_off_cloud_noops(self, tmp_path):
        cs = CloudState(cfg=CloudStateConfig(bucket=None), root=str(tmp_path))
        assert cs.pull_altdata() is False        # clean, not an error
        cs.push_altdata()                        # no raise

    def test_pull_syncs_each_dir_under_altdata_prefix(self, tmp_path):
        cs, rec = _cloud(tmp_path)
        assert cs.pull_altdata() is True
        syncs = [c for c in rec.calls if c[:2] == ["s3", "sync"]]
        assert len(syncs) == len(ALTDATA_DIRS)
        for c, rel in zip(syncs, ALTDATA_DIRS):
            assert c[2] == f"s3://archondex-results-test/{ALTDATA_PREFIX}/{rel}"  # S3 -> local
            assert c[3] == str(tmp_path / rel)

    def test_push_only_uploads_existing_dirs(self, tmp_path):
        cs, rec = _cloud(tmp_path)
        (tmp_path / ALTDATA_DIRS[0]).mkdir(parents=True, exist_ok=True)  # only the first exists
        cs.push_altdata()
        syncs = [c for c in rec.calls if c[:2] == ["s3", "sync"]]
        assert len(syncs) == 1
        assert syncs[0][2] == str(tmp_path / ALTDATA_DIRS[0])            # local -> S3
        assert syncs[0][3] == f"s3://archondex-results-test/{ALTDATA_PREFIX}/{ALTDATA_DIRS[0]}"

    def test_altdata_prefix_distinct_from_state_prefix(self, tmp_path):
        cs, _ = _cloud(tmp_path)
        assert cs.cfg.s3_root.endswith("/paper_state")
        assert cs._altdata_s3("x").startswith(f"s3://{cs.cfg.bucket}/{ALTDATA_PREFIX}/")


# ===================================================================== #
# run_altdata_archive — fail-open + freshness (the LOUD zero-snapshot flag)
# ===================================================================== #
class TestRunArchive:
    def _patch_archivers(self, monkeypatch, altdata_fn=None, pos_raises=False):
        import scripts.archive_altdata_t136 as ad
        import scripts.archive_positioning_t136 as ap
        ok = lambda *a, **k: "ok"
        # T-335: gdelt retired to Archive/ — removed from this patch list.
        for name in ["pull_gpr", "pull_epu",
                     "snapshot_polymarket", "snapshot_kalshi",
                     "snapshot_kxfed", "pull_fred_rate_path",
                     "snapshot_cef", "pull_form4_index", "pull_usaspending"]:
            monkeypatch.setattr(ad, name, altdata_fn or ok)
        for name in ["pull_sec_ftd", "pull_naaim", "pull_finra_margin",
                     "pull_finra_short_interest"]:
            monkeypatch.setattr(ap, name,
                                (lambda *a, **k: (_ for _ in ()).throw(RuntimeError("boom")))
                                if pos_raises else ok)
        monkeypatch.setattr(ap, "pull_regsho_short_volume", lambda days_back: "ok")
        # T-432: the reader that replaced pull_finra_short_interest in the daily run.
        import scripts.archive_short_interest as si
        monkeypatch.setattr(si, "pull_short_interest", ok)

    def test_a_raising_source_never_propagates(self, monkeypatch, tmp_path):
        def boom():
            raise ConnectionError("upstream 503")
        self._patch_archivers(monkeypatch, altdata_fn=boom, pos_raises=True)
        today = pd.Timestamp.now().strftime("%Y-%m-%d")
        _write_snapshot(tmp_path, "data/macro_data/alt/kalshi_snapshots.parquet", today, 5)
        res = aa.run_altdata_archive(str(tmp_path))          # must NOT raise
        assert res.ran is True
        assert any("FAILED" in r for r in res.reports)       # captured, not raised
        # T-335: assert the SNAPSHOT component (tmp_path has no other feeds, so the
        # cadence gate correctly reports them unmonitorable — a separate alarm).
        assert res.snapshot_degraded is False                 # kalshi still landed → healthy

    def test_zero_snapshot_day_flags_degraded_loudly(self, monkeypatch, tmp_path):
        self._patch_archivers(monkeypatch)                   # sources "succeed" but write nothing
        # no snapshot parquets on disk at all → zero fresh rows everywhere
        res = aa.run_altdata_archive(str(tmp_path))
        assert res.snapshot_degraded is True
        assert res.fresh_rows == {"kalshi": 0, "kxfed": 0, "polymarket": 0}
        assert "ZERO market-snapshot" in res.reason

    def test_fresh_rows_defeat_dedup_blindness(self, monkeypatch, tmp_path):
        self._patch_archivers(monkeypatch)
        today = pd.Timestamp.now().strftime("%Y-%m-%d")
        # a STALE file (yesterday only) must read as zero-fresh, not healthy
        _write_snapshot(tmp_path, "data/macro_data/alt/kxfed_snapshots.parquet"
                        .replace("kxfed_", "kalshi_kxfed_"), "2000-01-01", 9)
        res = aa.run_altdata_archive(str(tmp_path))
        assert res.fresh_rows["kxfed"] == 0                  # stale rows are not fresh
        assert res.snapshot_degraded is True
        # now land today's kxfed rows → healthy
        _write_snapshot(tmp_path, "data/macro_data/alt/kalshi_kxfed_snapshots.parquet", today, 100)
        res2 = aa.run_altdata_archive(str(tmp_path))
        assert res2.fresh_rows["kxfed"] == 100
        assert res2.snapshot_degraded is False


# ===================================================================== #
# heartbeat.record_altdata — LOUD but orthogonal to the trading verdict
# ===================================================================== #
class TestHeartbeatAltdata:
    def test_degraded_writes_block_notifies_but_not_trading_alert(self, tmp_path):
        hb = PaperHeartbeat(root=str(tmp_path))
        # a prior canonical trading run exists in the status file
        hb.record_run("2026-07-07", reconcile_clean_cycles=1, reconcile_total_cycles=1,
                      halted=False, submitted=0, fills=0, account_explained=True)
        status0 = json.loads(hb.status_path.read_text())
        assert status0["alert"] is False and status0["last_run"]["canonical"] is True

        hb.record_altdata(degraded=True, reason="ZERO snapshots",
                          fresh_rows={"kalshi": 0, "kxfed": 0, "polymarket": 0})
        status = json.loads(hb.status_path.read_text())
        # the alt-data block is present + degraded
        assert status["altdata"]["degraded"] is True
        assert status["altdata"]["fresh_rows"]["kxfed"] == 0
        # the TRADING verdict is untouched (fail-open — no false paper alarm)
        assert status["alert"] is False
        assert status["last_run"]["canonical"] is True
        # but it fired the LOUD notify channel (append-only alert log)
        assert hb.alert_log.exists() and "ALTDATA" in hb.alert_log.read_text()

    def test_healthy_altdata_is_quiet(self, tmp_path):
        hb = PaperHeartbeat(root=str(tmp_path))
        hb.record_altdata(degraded=False, reason="3/3 fresh",
                          fresh_rows={"kalshi": 5, "kxfed": 100, "polymarket": 7})
        status = json.loads(hb.status_path.read_text())
        assert status["altdata"]["degraded"] is False
        assert not hb.alert_log.exists()          # no alert on a healthy day


# ===================================================================== #
# T-335 — the per-feed staleness-budget gate (the durable close of the
# silent-stop class: no archiver outside the degraded-loudly gate)
# ===================================================================== #
class TestFeedHealthGate:
    def test_every_live_feed_is_gated(self):
        """The GDELT failure mode was 'archiver outside the gated set'. Any feed the
        orchestrator runs must appear in _FEED_HEALTH — this test is the tripwire."""
        gated = {n for n, *_ in aa._FEED_HEALTH}
        for feed in ("kalshi", "kxfed", "polymarket", "cef", "form4", "usaspending",
                     "regsho", "naaim", "sec_ftd", "finra_short_interest", "finra_margin"):
            assert feed in gated, f"{feed} runs but is NOT gated — the GDELT failure mode"

    def test_unparseable_dates_count_as_failure(self, tmp_path):
        """You cannot monitor what you cannot age: a feed with no parseable date
        column must FAIL the gate, not pass silently."""
        detail, stale = aa.assess_feed_health(tmp_path)      # nothing on disk
        assert stale, "missing feeds must be reported, not silently OK"
        # T-340b: local-only feeds are EXEMPT by ruling; every NON-exempt feed must fail.
        assert all(v["ok"] is False for v in detail.values() if not v.get("exempt"))

    def test_fresh_feed_within_budget_passes(self, tmp_path):
        # 2026-11-19: was the CEF panel, now RETIRED (exempt); any live snapshot feed serves.
        p = tmp_path / "data/macro_data/alt/polymarket_snapshots.parquet"
        p.parent.mkdir(parents=True, exist_ok=True)
        today = pd.Timestamp.now().strftime("%Y-%m-%d")
        pd.DataFrame({"snap_date": [today], "id": ["X"]}).to_parquet(p, index=False)
        detail, _ = aa.assess_feed_health(tmp_path)
        assert detail["polymarket"]["ok"] is True and detail["polymarket"]["age_days"] == 0

    # ---- 2026-11-19: the two alarms that cried wolf every day ---------------- #
    def test_cef_is_retired_not_gated_and_not_pulled(self, monkeypatch, tmp_path):
        """The CEF source died 2026-10-19 and its only consumer (T-379) closed, so the
        panel left the same-day snapshot list (the local verifier's exit-1 every day),
        is EXEMPT with a reason in the cadence gate, and is no longer pulled."""
        assert "cef" not in {s for s, *_ in aa._SNAPSHOT_FRESHNESS}
        exempt = {n: e for n, *_rest, e in aa._FEED_HEALTH}
        assert exempt["cef"] and exempt["cef"].startswith("RETIRED 2026-11-19")
        import scripts.archive_altdata_t136 as ad
        TestRunArchive._patch_archivers(TestRunArchive(), monkeypatch)

        def must_not_run():
            raise AssertionError("the retired CEF pull ran")
        monkeypatch.setattr(ad, "snapshot_cef", must_not_run)
        res = aa.run_altdata_archive(str(tmp_path))
        assert not any(r.startswith("[D] cef:") for r in res.reports)
        assert "cef" not in res.fresh_rows and res.feed_health["cef"].get("exempt")

    def test_credit_oas_is_local_only_exempt_in_the_cloud_gate(self, tmp_path):
        """The cloud pulse never pulls credit OAS, so in-container the gate read it
        'no-date' on every run — a permanent degraded flag. It is exempt WITH a reason."""
        detail, stale = aa.assess_feed_health(tmp_path)          # nothing on disk
        assert detail["credit_oas"]["ok"] is True and detail["credit_oas"]["exempt"]
        assert not any(s.startswith("credit_oas") for s in stale)

    def test_every_exempt_feed_states_its_reason(self):
        for name, *_rest, exempt in aa._FEED_HEALTH:
            assert exempt is None or (isinstance(exempt, str) and len(exempt) > 40), name

    def test_excel_serial_dates_are_ageable(self, tmp_path):
        """Excel serials must parse to a real date. Tested against `_newest` DIRECTLY:
        NAAIM was the only feed carrying fmt="excel", and exempting it (below) would
        otherwise have silently orphaned this parser's only coverage."""
        p = tmp_path / "serials.parquet"
        today = pd.Timestamp.now().normalize()
        serial = (today - pd.Timestamp("1899-12-30")).days
        pd.DataFrame({"date": [serial]}).to_parquet(p, index=False)
        assert pd.Timestamp(aa._newest(p, "date", "excel")).normalize() == today

    def test_naaim_is_exempt_with_a_reason_that_names_the_cause(self):
        """The 2026-08-25 ruling: the collector is broken by a site redesign and the
        feed has zero code consumers, so it is exempt-with-reason rather than a
        permanent true alarm. The reason must stay specific enough to un-exempt on."""
        row = next(r for r in aa._FEED_HEALTH if r[0] == "naaim")
        exempt = row[5]
        assert exempt, "naaim must carry an explicit exemption reason, never a silent pass"
        assert "consumer" in exempt.lower() and "redesign" in exempt.lower()

    def test_exempt_feeds_all_carry_a_written_reason(self):
        """No feed may be exempted by omission — `exempt` is the reason string itself."""
        for name, _rel, _col, _b, _f, exempt in aa._FEED_HEALTH:
            if exempt is not None:
                assert isinstance(exempt, str) and len(exempt) > 40, name


def _stub_collectors(monkeypatch):
    """No-op the real archivers: these tests exercise the ALARM LOGIC, not the network."""
    import scripts.archive_altdata_t136 as ad
    import scripts.archive_positioning_t136 as ap
    ok = lambda *a, **k: "ok"
    for name in ["pull_gpr", "pull_epu", "snapshot_polymarket", "snapshot_kalshi",
                 "snapshot_kxfed", "pull_fred_rate_path", "snapshot_cef",
                 "pull_form4_index", "pull_usaspending", "pull_credit_spread_oas"]:
        if hasattr(ad, name):
            monkeypatch.setattr(ad, name, ok)
    for name in ["pull_sec_ftd", "pull_naaim", "pull_finra_margin",
                 "pull_finra_short_interest"]:
        if hasattr(ap, name):
            monkeypatch.setattr(ap, name, ok)
    monkeypatch.setattr(ap, "pull_regsho_short_volume", lambda days_back: "ok")
    import scripts.archive_short_interest as si
    monkeypatch.setattr(si, "pull_short_interest", ok)


class TestAlarmMessagesDoNotContradictTheirNumbers:
    """T-340 regression: a cadence-only failure printed 'ZERO market-snapshot rows
    landed ... {kalshi: 287, polymarket: 568}' — the message contradicted by its own
    numbers in the same string. Each alarm must describe only what it detected."""

    def test_cadence_failure_does_not_claim_zero_snapshots(self, monkeypatch, tmp_path):
        _stub_collectors(monkeypatch)
        today = pd.Timestamp.now().strftime("%Y-%m-%d")
        for src, rel, _ in aa._SNAPSHOT_FRESHNESS:          # all snapshots FRESH
            _write_snapshot(tmp_path, rel, today, 100)
        monkeypatch.setattr(aa, "assess_feed_health",
                            lambda root: ({}, ["gpr_daily(no-date)"]))  # cadence FAILS
        res = aa.run_altdata_archive(str(tmp_path))
        assert res.snapshot_degraded is False, "snapshots landed — must not be flagged"
        assert res.stale_degraded is True
        assert res.degraded is True
        assert "ZERO market-snapshot" not in res.reason, \
            "cadence-only failure must NOT claim zero snapshots"
        assert "STALE/UNMONITORABLE" in res.reason
        assert "sources fresh" in res.reason                # states what DID land

    def test_snapshot_failure_still_says_zero(self, monkeypatch, tmp_path):
        _stub_collectors(monkeypatch)
        monkeypatch.setattr(aa, "assess_feed_health", lambda root: ({}, []))
        res = aa.run_altdata_archive(str(tmp_path))         # nothing on disk
        assert res.snapshot_degraded is True
        assert "ZERO market-snapshot" in res.reason


class TestLocalOnlyExemptions:
    """T-340b (director ruling): gpr_daily + finra_margin are LOCAL-ONLY Phase-A
    feeds — EXEMPTED-WITH-REASON in the gate rather than failed. The gate's job is
    to DECLARE what the cloud actually collects; failing a feed the cloud was never
    going to collect is the false-alarm class that causes alarm fatigue."""

    def test_local_only_feeds_are_exempt_with_a_stated_reason(self, tmp_path):
        detail, stale = aa.assess_feed_health(tmp_path)      # nothing on disk
        for feed in ("gpr_daily", "finra_margin"):
            assert detail[feed]["ok"] is True, f"{feed} must not fail the gate"
            assert detail[feed].get("exempt"), f"{feed} must carry a stated reason"
            assert "no cloud consumer" in detail[feed]["exempt"]
            assert not any(feed in s for s in stale), f"{feed} must not be an offender"

    def test_exemption_is_declared_not_silent(self):
        """An exemption with no reason is indistinguishable from a forgotten feed."""
        for name, *_rest in aa._FEED_HEALTH:
            exempt = _rest[-1]
            if exempt is not None:
                assert isinstance(exempt, str) and len(exempt) > 20, \
                    f"{name}: exemption must state WHY, not just be flagged"

    def test_non_exempt_feeds_still_fail_when_stale(self, tmp_path):
        """The exemption must not become a blanket amnesty."""
        detail, stale = aa.assess_feed_health(tmp_path)
        assert any("kalshi" in s for s in stale), "gated feeds must still be checked"
