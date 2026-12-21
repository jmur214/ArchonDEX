"""The FRED key must never leave ``MacroDataManager`` in printed or raised text.

A requests error quotes the full request URL, ``api_key=...`` included. These
tests drive a REAL failed request (a closed local port), so the leak is the
library's own text, not a hand-written stand-in (T-452 review, 2026-12-21).
"""
from __future__ import annotations

import json
import socket
import traceback
from unittest.mock import patch

import pandas as pd
import pytest

from engines.data_manager import macro_data
from engines.data_manager.macro_data import (
    MacroDataError,
    MacroDataManager,
    redact_api_key,
)

FAKE_KEY = "f4k3k3y0123456789abcdefdeadbeef9"  # 32 chars, the FRED key's shape


def _closed_port_url() -> str:
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return f"http://127.0.0.1:{port}/fred/series/observations"


def _assert_no_key(text: str) -> None:
    assert FAKE_KEY not in text
    for i in range(len(FAKE_KEY) - 7):
        assert FAKE_KEY[i:i + 8] not in text, f"fragment at {i} leaked"


def _seed_cache(mgr: MacroDataManager, series_id: str) -> None:
    df = pd.DataFrame(
        {"value": [1.0, 2.0]},
        index=pd.DatetimeIndex(["2024-01-02", "2024-01-03"], name="date"),
    )
    mgr._save(series_id, df)


@pytest.fixture
def mgr(tmp_path, monkeypatch):
    monkeypatch.setattr(macro_data, "FRED_API_BASE", _closed_port_url())
    return MacroDataManager(api_key=FAKE_KEY, cache_dir=tmp_path, timeout_s=2)


def test_the_unredacted_library_text_does_carry_the_key(mgr):
    """Witness the hazard: without the fix, the raw error text holds the key."""
    import requests
    with pytest.raises(requests.RequestException) as ei:
        requests.get(macro_data.FRED_API_BASE,
                     params={"series_id": "DGS10", "api_key": FAKE_KEY}, timeout=2)
    assert FAKE_KEY in str(ei.value)


def test_failed_request_without_cache_raises_without_the_key(mgr):
    with pytest.raises(MacroDataError) as ei:
        mgr.fetch_series("DGS10", force=True)
    exc = ei.value
    _assert_no_key(str(exc))
    _assert_no_key(repr(exc))
    assert exc.__cause__ is None and exc.__suppress_context__
    _assert_no_key("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))
    assert "api_key=<redacted>" in str(exc)  # the reason survives, minus the key


def test_failed_request_with_cache_serves_it_loudly_without_the_key(mgr, capsys):
    _seed_cache(mgr, "DGS10")
    df = mgr.fetch_series("DGS10", force=True)
    assert len(df) == 2
    out, err = capsys.readouterr()
    _assert_no_key(out + err)
    assert "SERVING STALE CACHE" in err and "DGS10" in err


def test_debug_logging_path_also_clean(mgr, capsys, monkeypatch):
    """With the module's debug printer forced on, nothing it prints holds the key."""
    monkeypatch.setattr(macro_data, "_log", lambda msg: print(f"[MACRO_DATA] {msg}"))
    _seed_cache(mgr, "DGS10")
    mgr.fetch_series("DGS10", force=True)
    with pytest.raises(MacroDataError):
        mgr.fetch_panel(series_ids=["UNRATE"], force=True)
    out, err = capsys.readouterr()
    _assert_no_key(out + err)


def test_panel_failure_message_has_no_key(mgr):
    with pytest.raises(MacroDataError) as ei:
        mgr.fetch_panel(series_ids=["DGS10", "UNRATE"], force=True)
    _assert_no_key(str(ei.value))


class _Resp:
    def __init__(self, status: int, text: str):
        self.status_code = status
        self.text = text

    def json(self):
        return json.loads(self.text)


def test_redirect_is_refused_and_not_followed(tmp_path):
    mgr = MacroDataManager(api_key=FAKE_KEY, cache_dir=tmp_path)
    with patch.object(macro_data.requests, "get",
                      return_value=_Resp(302, "")) as g:
        with pytest.raises(MacroDataError) as ei:
            mgr.fetch_series("DGS10", force=True)
    assert g.call_args.kwargs.get("allow_redirects") is False
    assert "redirect" in str(ei.value)
    _assert_no_key(str(ei.value))


def test_error_body_echoing_the_key_is_redacted_before_the_cut(tmp_path):
    mgr = MacroDataManager(api_key=FAKE_KEY, cache_dir=tmp_path)
    # The key straddles the 200-character cut: a cut-then-redact would leak a fragment.
    body = "x" * 190 + FAKE_KEY + " and api_key=" + FAKE_KEY
    with patch.object(macro_data.requests, "get", return_value=_Resp(400, body)):
        with pytest.raises(MacroDataError) as ei:
            mgr.fetch_series("DGS10", force=True)
    _assert_no_key(str(ei.value))


@pytest.mark.parametrize("text", [
    f"url?series_id=X&api_key={FAKE_KEY}&file_type=json",
    f"key {FAKE_KEY} in prose",
    f"cut fragment {FAKE_KEY[5:17]} only",
    f"API_KEY={FAKE_KEY[:12]}",
])
def test_redact_api_key_forms(text):
    _assert_no_key(redact_api_key(text, FAKE_KEY))


def test_redact_without_a_key_still_clears_the_query_value():
    assert redact_api_key("a?api_key=SOMETHING&b=1", None) == "a?api_key=<redacted>&b=1"
