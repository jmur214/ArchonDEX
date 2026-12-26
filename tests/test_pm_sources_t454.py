"""tests/test_pm_sources_t454.py — the PM desk's four extra sources and the book without its
stops (T-454). Everything runs offline: the FINRA file, the SEC, Alpaca and Alpha Vantage are
stand-ins that answer in the services' own formats.

What these lock:
  short interest   a row counts from its arrival; a share class is not another fund's name
  insider trades   what the insider chose to do, read from the filing; "could not read it" is
                   never "nobody traded"
  options          usable quotes only, priced against the session they are from
  estimates        inside the free limits; a refusal quotes our key and must go no further
  switches         off is absent, on without data is named, a misspelt switch stops the desk
  no stops         the same calls when no stop sells; it can never cost the desk its own row
"""
import datetime as dt
import json
import math
import sys
import types
from pathlib import Path

import pandas as pd
import pytest

from intelligence.pm_desk import pm_book, pm_sources as src
from intelligence.pm_desk.pm_tools import (
    MAX_RESULT_CHARS, PM_TOOL_SPECS, ExtraTool, PMData, build_pm_tools, unavailable_tools)
from paper_trader import pm_desk_step as step
from scripts import run_pm_desk as runner

sys.path.insert(0, str(Path(__file__).resolve().parent))
import test_pm_desk as d                                      # noqa: E402
import test_pm_desk_step_t450 as s                            # noqa: E402
from test_pm_desk import closes, root                         # noqa: E402,F401

pytest.importorskip("pyarrow")
AS_OF = d.AS_OF                                               # Friday 2026-11-27
KEY = "KEY0000SECRET000"


def _data(**kw):
    kw = {"closes": {}, "universe": ["AAA", "BBB", "CCC", "BRK.B"], **kw}
    return PMData(as_of=kw.pop("as_of", AS_OF), **kw)


def _ask(name, reader, **inp):
    """What the model is sent for one call, through the desk's own dispatcher."""
    data = _data(extra={name: ExtraTool(src.SOURCE_SPECS[name], reader)})
    text, is_error = build_pm_tools(data).execute(name, inp)
    assert "truncated" not in text
    return (text if is_error else json.loads(text)), is_error


# ── short interest ─────────────────────────────────────────────────────────────
def _short(tmp_path, *rows, **kw):
    return src.short_interest_tool(d._short_file(tmp_path, *rows), _data(**kw))


def test_a_short_interest_row_counts_from_the_day_it_arrived(tmp_path):
    rows = [{"settlementDate": "2026-10-30", "archive_vintage": None, "recovered": None,
             "currentShortPositionQuantity": 900_000},          # before arrivals were stamped
            {"settlementDate": "2026-11-13", "archive_vintage": "2026-11-23"},
            {"settlementDate": "2026-11-30", "archive_vintage": "2026-12-14"}]

    def newest(as_of):
        reader = _short(tmp_path, *rows, as_of=as_of)
        return reader and reader({"tickers": ["AAA"]})["newest_settlement_date"]

    assert newest("2026-11-20") == "2026-10-30"                 # 11-13 had not arrived yet
    assert newest("2026-11-23") == "2026-11-13"
    assert newest("2026-12-11") == "2026-11-13" and newest("2026-12-14") == "2026-11-30"
    # the unstamped row: due Monday 11-16, and only called late after two more sessions
    assert newest("2026-11-17") is None and newest("2026-11-18") == "2026-10-30"


def test_short_interest_with_nothing_recent_is_no_source(tmp_path):
    assert src.short_interest_tool(tmp_path / "none.parquet", _data()) is None
    assert _short(tmp_path, {}, as_of="2027-01-12") is not None
    assert _short(tmp_path, {}, as_of="2027-01-13") is None     # 61 days old


def test_what_the_desk_is_told_about_short_interest(tmp_path):
    reader = _short(tmp_path, {"settlementDate": "2026-10-30", "archive_vintage": "2026-11-16",
                               "currentShortPositionQuantity": 1_000_000,
                               "averageDailyVolumeQuantity": 400_000}, {},
                    {"symbolCode": "BBB", "currentShortPositionQuantity": 100_000,
                     "daysToCoverQuantity": 1.0},               # FINRA shows 1 for all below 1
                    {"symbolCode": "CCC", "stockSplitFlag": "S",
                     "currentShortPositionQuantity": 9_000_000},
                    {"symbolCode": "OLD", "settlementDate": "2026-10-30",
                     "archive_vintage": "2026-11-16"})
    got, is_error = _ask("short_interest", reader, tickers=["AAA", "bbb", "CCC", "OLD", "NOPE"])
    a, b, c, old, nope = got["rows"]
    assert not is_error and got["newest_settlement_date"] == "2026-11-13" and "stale" not in got
    assert (a["shares_short"], a["change_pct"], a["days_to_cover"]) == (1_100_000, 10.0, 2.2)
    assert a["earlier"] == [["2026-10-30", 1_000_000, 2.5]]
    assert b["days_to_cover"] == 0.2
    assert [x["days_to_cover_percentile"] for x in (b, a, c)] == [33, 67, 100]
    assert c["change_pct"] is None and c["split_since_the_file_before"] is True
    assert old["not_in_the_newest_file"] is True and old["days_to_cover_percentile"] is None
    assert nope == {"symbol": "NOPE",
                    "error": "not in FINRA's files from 2026-10-30 to 2026-11-13"}


def test_a_share_class_is_not_another_funds_name(tmp_path):
    """FINRA writes BRK.B as BRKB. It also lists an unrelated fund called BRKC."""
    reader = _short(tmp_path, {"symbolCode": "BRKB", "issueName": "Berkshire Hathaway Inc."},
                    {"symbolCode": "BRKC", "issueName": "Some Leveraged Fund",
                     "marketClassCode": "ARCA"})
    b, dash, c, fund = reader({"tickers": ["BRK.B", "BRK.C", "BRKC"]})["rows"][:1] + [
        reader({"tickers": ["BRK-B"]})["rows"][0], reader({"tickers": ["BRK.C"]})["rows"][0],
        reader({"tickers": ["BRKC"]})["rows"][0]]
    assert b["company"] == dash["company"] == "Berkshire Hathaway Inc."
    assert "error" in c and fund["company"] == "Some Leveraged Fund"


def test_a_missing_file_and_names_past_the_limit_are_said(tmp_path):
    reader = _short(tmp_path, {}, as_of="2026-12-17")           # 11-30 was late after 12-16
    names = [f"N{i:02d}" for i in range(14)]
    got = reader({"tickers": names})
    assert got["stale"] == "the file for 2026-11-30 was due and is not in our archive"
    assert len(got["rows"]) == 12 and got["not_answered"] == ["N12", "N13"]
    assert "stale" not in _short(tmp_path, {}, as_of="2026-12-16")({"tickers": ["AAA"]})
    assert "error" in reader({"tickers": []}) and reader({"tickers": "AAA"})["rows"]


# ── insider trades ─────────────────────────────────────────────────────────────
CIK, OTHER_CIK = 1234, 9999


def _tx(code="S", side="D", shares="1000", price="50.0", date="2026-11-10", own="D",
        nature=None, left="5000", title="Common Stock"):
    pps = f"<value>{price}</value>" if price else '<footnoteId id="F1"/>'
    where = f"<natureOfOwnership><value>{nature}</value></natureOfOwnership>" if nature else ""
    return f"""<nonDerivativeTransaction>
      <securityTitle><value>{title}</value></securityTitle>
      <transactionDate><value>{date}</value></transactionDate>
      <transactionCoding><transactionFormType>4</transactionFormType>
        <transactionCode>{code}</transactionCode></transactionCoding>
      <transactionAmounts>
        <transactionShares><value>{shares}</value></transactionShares>
        <transactionPricePerShare>{pps}</transactionPricePerShare>
        <transactionAcquiredDisposedCode><value>{side}</value></transactionAcquiredDisposedCode>
      </transactionAmounts>
      <postTransactionAmounts><sharesOwnedFollowingTransaction><value>{left}</value>
        </sharesOwnedFollowingTransaction></postTransactionAmounts>
      <ownershipNature><directOrIndirectOwnership><value>{own}</value>
        </directOrIndirectOwnership>{where}</ownershipNature>
    </nonDerivativeTransaction>"""


def _owner(name="DOE JANE", rel="<isOfficer>1</isOfficer><officerTitle>CFO</officerTitle>"):
    return (f"<reportingOwner><reportingOwnerId><rptOwnerCik>1</rptOwnerCik><rptOwnerName>{name}"
            f"</rptOwnerName></reportingOwnerId><reportingOwnerRelationship>{rel}"
            f"</reportingOwnerRelationship></reportingOwner>")


OPTION = """<derivativeTable><derivativeTransaction>
  <securityTitle><value>Call Option (right to buy)</value></securityTitle>
  <transactionDate><value>2026-11-10</value></transactionDate>
  <transactionCoding><transactionCode>{}</transactionCode></transactionCoding>
  <transactionAmounts><transactionShares><value>50000</value></transactionShares>
  </transactionAmounts></derivativeTransaction></derivativeTable>"""


def _form4(*txs, issuer=CIK, owners=None, plan="0", extra=""):
    return f"""<?xml version="1.0"?>
<ownershipDocument><schemaVersion>X0609</schemaVersion><documentType>4</documentType>
  <issuer><issuerCik>{issuer:010d}</issuerCik><issuerName>Acme Corp</issuerName></issuer>
  {owners or _owner()}<aff10b5One>{plan}</aff10b5One>
  <nonDerivativeTable>{''.join(txs)}<nonDerivativeHolding><securityTitle><value>Common Stock
  </value></securityTitle></nonDerivativeHolding></nonDerivativeTable>{extra}
</ownershipDocument>"""


def _insiders(docs, *, forms=None, dates=None, clock=None, get_text=None, **kw):
    """The tool over ``docs`` (newest first), and the addresses it read."""
    n, asked = len(docs), []
    subs = {"name": "Acme Corp", "filings": {"recent": {
        "form": forms or ["4"] * n, "filingDate": dates or ["2026-11-12"] * n,
        "accessionNumber": [f"0000000001-26-{i:06d}" for i in range(n)],
        "primaryDocument": [f"xslF345X06/form{i}.xml" for i in range(n)]}}}

    def text(url):
        asked.append(url)
        return docs[int(url.rsplit("/form", 1)[1][:-4])]

    data = _data(sec_get_json=kw.pop("sec_get_json", lambda url: subs),
                 cik_of=lambda t: {"AAA": CIK}.get(t), funds=frozenset({"SPY"}), **kw)
    reader = src.insider_trades_tool(data, get_text or text, **({"clock": clock} if clock else {}))
    return reader, asked


def test_an_insiders_choices_are_read_from_the_filing():
    sale = _form4(_tx(code="M", side="A", price="10"),
                  _tx(shares="600", price="50.0", left="5400"),
                  _tx(shares="400.5", price="51.0", left="4999.5"),    # the same day's 2nd tranche
                  _tx(shares="100", price="52", own="I", nature="By Trust", left="700"),
                  _tx(code="F", shares="50"), plan="1")
    buy = _form4(_tx(code="P", side="A", shares="2000", price="49.5", left="12000"),
                 owners=_owner("ROE TRUST", "<isOther>1</isOther>")         # listed first
                 + _owner("ROE RICHARD", "<isDirector>true</isDirector>"))
    reader, asked = _insiders([sale, buy])
    got, is_error = _ask("insider_trades", reader, ticker="AAA")
    assert not is_error and (got["form4_filings"], got["read"], got["not_read"]) == (2, 2, {})
    assert asked[0] == ("https://www.sec.gov/Archives/edgar/data/1234/000000000126000000/"
                        "form0.xml")                             # the raw file, not its display copy
    bought, direct, trust = got["trades"]                        # purchases first, then by size
    assert (bought["who"], bought["role"], bought["trade"], bought["value_usd"]) == (
        "ROE RICHARD and 1 more", "director", "bought", 99_000)
    assert (direct["shares"], direct["avg_price"], direct["holds_after"]) == (1000, 50.4, 5000)
    assert direct["option_exercise_same_day"] is True and direct["plan_10b5_1"] is True
    assert (trust["held"], trust["shares"]) == ("indirectly", 100)
    assert got["bought"] == {"trades": 1, "insiders": 1, "value_usd": 99_000,
                             "value_usd_under_10b5_1_plans": 0}
    assert got["sold"]["value_usd"] == got["sold"]["value_usd_under_10b5_1_plans"] == 55_626
    assert got["other_transactions"] == {"M": 1, "F": 1}


def test_a_trade_without_a_price_is_shown_and_not_valued_at_zero():
    """Real filings do this: a sale to a relative's trust, its terms in a footnote."""
    reader, _ = _insiders([_form4(_tx(price=None, shares="96313001"), _tx(shares="10"))])
    got = reader({"ticker": "AAA"})
    assert [t["shares"] for t in got["trades"]] == [96_313_011]  # one day, one account
    assert got["trades"][0]["shares_without_a_price"] == 96_313_001
    reader, _ = _insiders([_form4(_tx(price=None)), _form4(_tx(shares="10"))])
    got = reader({"ticker": "AAA"})
    assert got["trades"][0]["value_usd"] is None                 # shown first, never cut off
    assert got["sold"]["shares_without_a_price"] == 1000 and got["sold"]["value_usd"] == 500


def test_a_total_that_leaves_shares_out_says_how_many():
    """1,000 shares sold at $50 and 90,000 without a price, one day, one account."""
    got = _insiders([_form4(_tx(), _tx(price=None, shares="90000"))])[0]({"ticker": "AAA"})
    assert got["sold"] == {"trades": 1, "insiders": 1, "value_usd": 50_000,
                           "value_usd_under_10b5_1_plans": 0, "shares_without_a_price": 90_000}


def test_an_old_trade_reported_late_is_not_a_recent_one():
    late = _form4(_tx(code="P", side="A", shares="100000", price="40", date="2024-05-01"))
    after = _form4(_tx(date="2026-11-13"))                       # a day after it was filed
    got = _insiders([late, after, _form4(_tx(shares="7"))])[0]({"ticker": "AAA"})
    assert got["bought"]["trades"] == got["bought"]["value_usd"] == 0
    assert [t["shares"] for t in got["trades"]] == [7]
    assert got["purchases_and_sales_left_out"] == {"made before 2026-08-29, reported late": 1,
                                                   "unclear in the filing": 1}


def test_a_purchase_or_sale_that_cannot_be_understood_is_counted_as_one():
    odd = [_tx(code="P", side="A", shares=""), _tx(side=""), _tx(code=""), _tx(code="P", side="D"),
           _tx(date="")]
    got = _insiders([_form4(*odd, _tx(code="G"))])[0]({"ticker": "AAA"})
    assert got["purchases_and_sales_left_out"] == {"unclear in the filing": 5}
    assert got["other_transactions"] == {"G": 1} and got["trades"] == []


def test_trades_and_grants_in_options_are_counted():
    """A filing with nothing but 50,000 call options bought is not "nothing happened"."""
    got = _insiders([_form4(extra=OPTION.format("P")), _form4(extra=OPTION.format("A")),
                     _form4(_tx(code="M", side="A"), extra=OPTION.format("M"))])[0]({"ticker": "AAA"})
    assert got["derivative_transactions"] == {"P": 1, "A": 1, "M": 1}
    assert got["other_transactions"] == {"M": 1} and got["bought"]["trades"] == 0
    assert "a P or S there is a trade that is not listed here" in got["notes"]


def test_filings_that_cannot_be_read_are_never_nobody_traded():
    bad = ['<!DOCTYPE x [<!ENTITY a "b">]>' + _form4(_tx()), "<html>blocked</html>", None,
           "x" * (src.MAX_FORM4_CHARS + 1), "<ownershipDocument>"]
    reader, _ = _insiders(bad)
    assert _ask("insider_trades", reader, ticker="AAA") == ("error: NoFilingCouldBeRead", True)
    reader, _ = _insiders([*bad, _form4(_tx())])
    got = reader({"ticker": "AAA"})
    assert got["read"] == 1 and got["not_read"] == {"could not be read": 5}
    # nobody filed at all: that one IS nobody traded
    got = _insiders([])[0]({"ticker": "AAA"})
    assert got["form4_filings"] == 0 and got["trades"] == [] and got["sold"]["trades"] == 0


def test_a_company_that_files_as_the_owner_of_another_is_not_its_own_insider():
    mine, other = _form4(_tx(shares="7")), _form4(_tx(code="P", side="A"), issuer=OTHER_CIK)
    got = _insiders([other, mine])[0]({"ticker": "AAA"})
    assert [t["shares"] for t in got["trades"]] == [7]
    assert got["not_read"] == {"about another company's shares": 1}
    got = _insiders([other])[0]({"ticker": "AAA"})               # nothing of its own: an answer
    assert got["read"] == 0 and got["trades"] == []


def test_only_form_4s_filed_in_the_90_days_up_to_the_call_are_read():
    docs = [_form4(_tx(shares=str(i + 1), date="2026-08-29")) for i in range(6)]
    reader, asked = _insiders(
        docs, forms=["4", "4", "4/A", "10-Q", "4", "4"],
        dates=["2026-11-30", AS_OF, "2026-11-20", "2026-11-19", "2026-08-29", "2026-08-28"])
    got = reader({"ticker": "AAA"})
    assert {t["shares"] for t in got["trades"]} == {2, 5} and len(asked) == 2
    assert got["not_read"] == {"amendments (4/A), not read": 1}
    assert (got["from"], got["to"]) == ("2026-08-29", AS_OF)


def test_insider_reading_is_bounded_and_says_what_it_did_not_reach():
    now = [0.0]

    def slow(url):
        now[0] += 6.0
        return _form4(_tx())

    reader, _ = _insiders([None] * 30, get_text=slow, clock=lambda: now[0])
    got = reader({"ticker": "AAA"})
    assert got["read"] == 4 and got["not_read"] == {"not reached": 26}      # 20 s a company
    assert reader({"ticker": "AAA"}) is got and now[0] == 24.0              # not read twice
    fast, asked = _insiders([_form4(_tx())] * 30)
    assert fast({"ticker": "AAA"})["read"] == len(asked) == src.INSIDER_MAX_FILINGS


def test_a_source_that_used_its_time_answers_no_more_companies():
    now = [0.0]
    run = src._RunTime(90.0, lambda: now[0])
    for _ in range(3):
        with run:
            now[0] += 31.0
    with pytest.raises(src.OutOfTimeForThisSource):
        run.__enter__()


def test_who_has_no_insiders_and_when_the_tool_is_not_there():
    reader, _ = _insiders([_form4(_tx())])
    assert "no insiders" in reader({"ticker": "SPY"})["error"]
    assert "no SEC registrant" in reader({"ticker": "ZZZ"})["error"]
    down, _ = _insiders([_form4(_tx())], sec_get_json=lambda url: None)
    assert _ask("insider_trades", down, ticker="AAA") == ("error: SecDidNotAnswer", True)
    odd, _ = _insiders([], sec_get_json=lambda url: {"filings": {"recent": {"form": ["4"]}}})
    assert _ask("insider_trades", odd, ticker="AAA") == ("error: UnexpectedAnswer", True)
    assert src.insider_trades_tool(_data(sec_get_json=dict, cik_of=int), None) is None


def test_the_longest_insider_answer_still_fits_and_is_whole_json():
    long = [_form4(_tx(shares="123456789", price="12345.67", date=f"2026-10-{i + 1:02d}", own="I",
                       nature="By a long family trust", title="Class A Common Stock, par value $0.001"),
                   owners=_owner("A" * 70, "<isOfficer>1</isOfficer><officerTitle>" + "T" * 80
                                 + "</officerTitle><isDirector>1</isDirector>"
                                   "<isTenPercentOwner>1</isTenPercentOwner>"), plan="1")
            for i in range(20)]
    got, _ = _ask("insider_trades", _insiders(long)[0], ticker="AAA")       # raises if cut off
    assert len(got["trades"]) == src.INSIDER_MAX_ROWS and got["trades_not_shown"] == 5
    assert len(json.dumps(got)) < MAX_RESULT_CHARS


# ── options ────────────────────────────────────────────────────────────────────
MON = dt.datetime(2026, 11, 30, 14, 45, tzinfo=dt.timezone.utc)             # 09:45 New York
EXPIRIES = ("2026-12-11", "2026-12-18", "2027-01-15", "2027-02-19", "2027-03-19")


def _norm(x):
    return 0.5 * (1.0 + math.erf(x / math.sqrt(2.0)))


def _option(price, strike, days, iv, kind):
    """(price, delta) of a European option, no rates."""
    sd = iv * math.sqrt(days / 365.0)
    d1 = math.log(price / strike) / sd + sd / 2.0
    call = price * _norm(d1) - strike * _norm(d1 - sd)
    return (call, _norm(d1)) if kind == "C" else (call - price + strike, _norm(d1) - 1.0)


class _Alpaca:
    """Answers the four requests in Alpaca's own format. Quotes are from ``quoted``."""

    def __init__(self, price=100.0, quoted="2026-11-30T14:29:58.123456789Z", root="AAA",
                 bid_size=5, iv=lambda strike, kind: 0.20 + (0.05 if kind == "P" else 0.0)):
        self.price, self.quoted, self.root = price, quoted, root
        self.bid_size, self.iv, self.budgets, self.chains = bid_size, iv, [], []

    def set_budget(self, seconds):
        self.budgets.append(seconds)

    def contracts(self, symbol, first, last, lo, hi):
        self.band = (lo, hi)
        return [{"symbol": f"{r}{e[2:4]}{e[5:7]}{e[8:]}{k}{int(x * 1000):08d}", "root_symbol": r,
                 "expiration_date": e, "style": "american", "open_interest": "10",
                 "open_interest_date": "2026-11-27"}
                for r in (self.root, "AAA1") for e in EXPIRIES
                if str(first) <= e <= str(last)
                for x in range(80, 121, 5) if lo <= x <= hi for k in "CP"]

    def chain(self, symbol, expiry, lo, hi, feed):
        self.chains.append(str(expiry))
        assert feed == "indicative"
        out = {}
        for c in self.contracts(symbol, expiry, expiry, lo, hi):
            kind, strike = c["symbol"][-9], int(c["symbol"][-8:]) / 1000.0
            iv = self.iv(strike, kind)
            mid, delta = _option(self.price, strike, (expiry - MON.date()).days, iv, kind)
            mid = max(mid, 0.05)
            out[c["symbol"]] = {
                "latestQuote": {"bp": mid * 0.98, "ap": mid * 1.02, "bs": self.bid_size, "as": 5,
                                "t": self.quoted},
                "impliedVolatility": iv, "greeks": {"delta": delta}}
        return out

    def stock_snapshots(self, symbols):
        return {x: {"latestTrade": {"p": self.price, "t": "2026-11-30T14:30:00Z"},
                    "dailyBar": {"c": self.price, "t": "2026-11-30T05:00:00Z"},
                    "prevDailyBar": {"c": 90.0, "t": "2026-11-27T05:00:00Z"}} for x in symbols}


def _options(alpaca, last=100.0, clock=None):
    days = d.DAYS[d.DAYS <= pd.Timestamp(AS_OF)]
    data = _data(closes={"AAA": d._series(last / 1.0004 ** len(days), 0.0004, days),
                         "BRK.B": d._series(400, 0.0001, days)}, benchmark="AAA")
    return src.options_tool(lambda sym, px: runner.fetch_option_rows(alpaca, sym, px, MON), data,
                            **({"clock": clock} if clock else {}))


def test_what_the_option_market_charges():
    a = _Alpaca()
    got, is_error = _ask("options", _options(a), ticker="AAA")
    assert not is_error and a.chains == ["2026-12-18", "2027-02-19"]        # monthlies only
    assert a.budgets == [runner.OPTION_SECONDS] and a.band == (80.0, 120.0)
    near, far = got["expiries"]
    assert (near["days"], far["days"]) == (18, 81) and got["price"] == 100.0
    assert near["implied_vol"] == 0.225                          # call 20 %, put 25 %
    want = 100 * sum(_option(100, 100, 18, iv, k)[0] for iv, k in ((.20, "C"), (.25, "P"))) / 100
    assert near["straddle_pct_of_price"] == pytest.approx(want, abs=0.06)
    assert near["straddle_spread_pct"] == 4.0
    assert far["put_minus_call_vol_25_delta"] == 0.05
    assert near["open_interest_puts"] == near["open_interest_calls"] == 90  # 9 strikes x 10
    assert got["newest_quote_utc"] == "2026-11-30 14:29"


def test_yesterdays_quotes_are_priced_against_yesterdays_close():
    """Before a stock's options are quoted today the quotes are the last session's: with a stock
    that gapped from 90 to 100 overnight, today's price would find the wrong strike."""
    a = _Alpaca(price=90.0, quoted="2026-11-27T17:59:00Z")
    a.stock_snapshots = lambda syms: {"AAA": {
        "latestTrade": {"p": 100.0, "t": "2026-11-30T14:30:00Z"},
        "dailyBar": {"c": 100.0, "t": "2026-11-30T05:00:00Z"},
        "prevDailyBar": {"c": 90.0, "t": "2026-11-27T05:00:00Z"}}}
    got, _ = _ask("options", _options(a, last=90.0), ticker="AAA")
    assert got["price"] == 90.0 and got["newest_quote_utc"] == "2026-11-27 17:59"
    assert got["expiries"][0]["implied_vol"] == 0.225


@pytest.mark.parametrize("alpaca", [
    _Alpaca(quoted="2026-11-25T17:59:00Z"),                      # older than the call's session
    _Alpaca(bid_size=0),                                         # quotes nobody stands behind
    _Alpaca(root="AAA2")])                                       # only another root is listed
def test_quotes_that_cannot_be_used_are_an_error_not_a_number(alpaca):
    assert _ask("options", _options(alpaca), ticker="AAA") == ("error: NoUsableQuotes", True)


def test_an_expiry_with_too_few_quotes_says_so_and_a_far_strike_is_not_at_the_money():
    a = _Alpaca()
    whole = a.chain
    a.chain = lambda *k: (whole(*k) if str(k[1]) != "2026-12-18"
                          else dict(list(whole(*k).items())[:4]))
    near, far = _options(a)({"ticker": "AAA"})["expiries"]
    assert near["usable_quotes"] == 4 and "too few" in near["error"] and "implied_vol" not in near
    assert "implied_vol" in far
    a = _Alpaca()
    whole = a.chain
    a.chain = lambda *k: {c: q for c, q in whole(*k).items()
                          if abs(int(c[-8:]) / 1000 / 100 - 1) > 0.05 + 1e-9}
    near = _options(a)({"ticker": "AAA"})["expiries"][0]
    assert near["usable_quotes"] == 12 and "implied_vol" not in near


def test_names_the_option_source_does_not_answer(tmp_path):
    reader = _options(_Alpaca())
    assert "share class" in reader({"ticker": "BRK-B"})["error"]
    assert "no price data" in reader({"ticker": "ZZZ"})["error"]
    assert src.options_tool(None, _data()) is None


def test_no_paper_keys_means_no_option_source(tmp_path, monkeypatch):
    for k in ("ALPACA_API_KEY", "ALPACA_SECRET_KEY", "APCA_API_KEY_ID", "APCA_API_SECRET_KEY"):
        monkeypatch.delenv(k, raising=False)
    assert runner._option_rows(tmp_path, MON) is None
    monkeypatch.setenv("ALPACA_API_KEY", "k")
    monkeypatch.setenv("ALPACA_SECRET_KEY", "s")
    assert runner._option_rows(tmp_path, MON) is not None        # builds; asks nothing yet


# ── analyst estimates ──────────────────────────────────────────────────────────
def _period(date, horizon="fiscal quarter", eps="2.0000", ago="1.6000", **kw):
    return {"date": date, "horizon": horizon, "eps_estimate_average": eps,
            "eps_estimate_high": "2.2000", "eps_estimate_low": "1.9000",
            "eps_estimate_analyst_count": "21.0000", "eps_estimate_average_7_days_ago": eps,
            "eps_estimate_average_30_days_ago": "1.9000", "eps_estimate_average_60_days_ago": None,
            "eps_estimate_average_90_days_ago": ago,
            "eps_estimate_revision_up_trailing_7_days": "1.0000",
            "eps_estimate_revision_down_trailing_7_days": None,
            "eps_estimate_revision_up_trailing_30_days": "7.0000",
            "eps_estimate_revision_down_trailing_30_days": None,
            "revenue_estimate_average": "18000000000.00", "revenue_estimate_high": "19000000000.00",
            "revenue_estimate_low": "17000000000.00", "revenue_estimate_analyst_count": "20.00", **kw}


class _AV:
    """Alpha Vantage as it answers: HTTP 200 whatever happens."""

    def __init__(self, *answers):
        self.answers, self.asked, self.now, self.slept = list(answers), [], 0.0, []

    def get(self, params):
        self.asked.append(params["symbol"])
        a = self.answers.pop(0) if self.answers else {"symbol": params["symbol"], "estimates": []}
        if isinstance(a, Exception):
            raise a
        return a

    def sleep(self, seconds):
        self.slept.append(round(seconds, 3))
        self.now += seconds

    def tool(self, **kw):
        service = src.AlphaVantage(KEY, get=self.get, sleep=self.sleep, clock=lambda: self.now)
        return src.analyst_estimates_tool(service, _data(funds=frozenset({"SPY"}), **kw))


LIMIT = {"Information": f"We have detected your API key as {KEY} and our standard API rate limit "
                        f"is 25 requests per day. Please subscribe to any of the premium plans"}
BURST = {"Information": "Thank you for using Alpha Vantage! Please consider spreading out your free "
                        "API requests more sparingly (1 request per second). You may subscribe to any "
                        "of the premium plans to lift the free key rate limit (25 requests per day)"}


def test_what_analysts_expect_and_how_it_moved():
    av = _AV({"symbol": "AAA", "estimates": [
        _period("2027-12-31", "fiscal year"), _period("2026-12-31", "fiscal year", eps="7.5"),
        _period("2027-03-31"), _period("2026-12-31", ago="-0.2"), _period("2026-09-30"),
        _period("2026-06-30"), _period("2017-03-31")]})
    got, is_error = _ask("analyst_estimates", av.tool(), ticker="AAA")
    assert not is_error and [p["ends"] for p in got["periods"]] == [
        "2026-09-30", "2026-12-31", "2026-12-31", "2027-03-31", "2027-12-31"]
    ended, year, quarter = got["periods"][:3]
    assert ended["already_ended"] is True and "already_ended" not in quarter
    assert year["period"] == "fiscal year" and year["eps"] == 7.5
    assert "eps_change_90d_pct" not in quarter                   # from a loss: no percentage
    after = got["periods"][3]
    assert (after["eps"], after["eps_90d_ago"], after["eps_change_90d_pct"]) == (2.0, 1.6, 25.0)
    assert (after["analysts"], after["raised_30d"], after["cut_30d"]) == (21, 7, None)
    assert after["revenue"] == 18e9


def test_the_estimates_service_is_asked_in_its_own_spelling_and_once_a_company():
    av = _AV({"symbol": "BRK-B", "estimates": [_period("2026-12-31")]})
    read = av.tool()
    assert read({"ticker": "BRK.B"}) == read({"ticker": "BRK/B"}) and av.asked == ["BRK-B"]
    assert "error" in read({"ticker": "SPY"}) and len(av.asked) == 1        # a fund costs nothing
    assert read({"ticker": "AAA"})["error"] == "no current estimates for this company"
    assert av.slept == [src.AV_PACE_S]                           # one request a second


def test_a_refusal_ends_the_asking_and_never_carries_the_key():
    av = _AV(LIMIT)
    data = _data(extra={"analyst_estimates": ExtraTool(src.SOURCE_SPECS["analyst_estimates"],
                                                       av.tool())})
    tools = build_pm_tools(data)
    said = [tools.execute("analyst_estimates", {"ticker": t}) for t in ("AAA", "BBB")]
    assert said == [("error: RequestLimitReached", True)] * 2 and av.asked == ["AAA"]
    assert KEY not in json.dumps(tools.trace_dicts())
    # a key it does not accept is refused the same way
    av = _AV({"Error Message": "the parameter apikey is invalid or missing."})
    assert _ask("analyst_estimates", av.tool(), ticker="AAA") == ("error: KeyRefused", True)


def test_a_failed_request_never_carries_the_address_and_a_dead_service_is_left_alone():
    boom = [OSError(f"https://www.alphavantage.co/query?apikey={KEY} timed out")] * 3
    av = _AV(*boom)
    read = av.tool()
    for sym in ("AAA", "BBB", "CCC"):
        with pytest.raises(src.ServiceDidNotAnswer) as e:
            read({"ticker": sym})
        assert KEY not in str(e.value) and e.value.__cause__ is e.value.__context__ is None
    assert av.asked == ["AAA", "BBB"]                            # the third is not tried


def test_asked_too_fast_is_asked_once_more_and_the_run_has_its_own_limit():
    av = _AV(BURST, {"symbol": "AAA", "estimates": [_period("2026-12-31")]}, BURST, BURST)
    read = av.tool()
    assert read({"ticker": "AAA"})["periods"] and av.asked == ["AAA", "AAA"]
    with pytest.raises(src.ServiceDidNotAnswer):
        read({"ticker": "BBB"})
    av = _AV()
    read = av.tool()
    for i in range(src.AV_MAX_REQUESTS):
        read({"ticker": f"N{i}"})
    with pytest.raises(src.RequestLimitReached):
        read({"ticker": "ONE_MORE"})
    assert len(av.asked) == src.AV_MAX_REQUESTS


def test_estimates_in_another_shape_are_never_no_estimates():
    renamed = {("average_eps" if k == "eps_estimate_average" else k): v
               for k, v in _period("2026-12-31").items()}
    undated = _period("not a date")
    for rows in ([renamed], [undated], ["text"], [renamed, _period("2017-03-31")]):
        av = _AV({"symbol": "AAA", "estimates": rows})
        assert _ask("analyst_estimates", av.tool(), ticker="AAA") == ("error: UnexpectedAnswer", True)
    av = _AV({"symbol": "AAA", "estimates": [renamed, _period("2027-03-31")]})
    assert len(av.tool()({"ticker": "AAA"})["periods"]) == 1
    # understood, and there is nothing current: that one IS no estimates
    av = _AV({"symbol": "AAA", "estimates": [_period("2017-03-31"),
                                             _period("2026-12-31", eps=None,
                                                     revenue_estimate_average=None)]})
    assert av.tool()({"ticker": "AAA"})["error"] == "no current estimates for this company"


def test_an_answer_about_another_company_is_not_used():
    av = _AV({"symbol": "AAAX", "estimates": [_period("2026-12-31")]})
    assert _ask("analyst_estimates", av.tool(), ticker="AAA") == ("error: UnexpectedAnswer", True)


def test_the_request_goes_to_one_host_with_no_name_on_it(monkeypatch):
    sent = {}

    class _Resp:
        def __init__(self):
            self.body = [b'{"symbol": "AAA", "estimates": []}', b""]

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read1(self, n):
            return self.body.pop(0)

    class _Opener:
        def open(self, req, timeout):
            sent.update(url=req.full_url, headers=dict(req.header_items()), timeout=timeout)
            return _Resp()

    def build(*handlers):
        sent["handlers"] = handlers
        return _Opener()

    monkeypatch.setattr(src.urllib.request, "build_opener", build)
    assert src._av_get({"function": "EARNINGS_ESTIMATES", "symbol": "AAA", "apikey": KEY}) == {
        "symbol": "AAA", "estimates": []}
    assert sent["url"].startswith("https://www.alphavantage.co/query?function=EARNINGS_ESTIMATES")
    assert sent["headers"] == {"User-agent": "research-client/1.0"}
    assert sent["handlers"][0].redirect_request(None, None, 302, "", {}, "https://x") is None
    # connecting counts: 19 seconds to open leaves one for the answer, 21 leaves none
    now = [0.0]
    monkeypatch.setattr(src, "time", types.SimpleNamespace(monotonic=lambda: now[0]))
    for took, whole in ((19.0, True), (21.0, False)):
        now[0] = 0.0
        monkeypatch.setattr(_Opener, "open", lambda self, req, timeout: (
            now.__setitem__(0, took), _Resp())[1])
        if whole:
            assert src._av_get({"apikey": KEY})["symbol"] == "AAA"
        else:
            with pytest.raises(Exception, match="deadline"):
                src._av_get({"apikey": KEY})


# ── the switches ───────────────────────────────────────────────────────────────
def _sources(root, **on):
    p = root / runner.CONFIG_REL
    cfg = json.loads(p.read_text())
    cfg["sources"] = {"_doc": "x", **{k: v if isinstance(v, dict) else {"on": v}
                                      for k, v in on.items()}}
    p.write_text(json.dumps(cfg))


def test_shipped_the_desk_is_off_and_so_are_the_two_sources_the_owner_must_settle():
    cfg = json.loads((d.REPO / runner.CONFIG_REL).read_text())
    assert cfg["enabled"] is False
    assert runner.source_switches(cfg) == {"short_interest": True, "insider_trades": True,
                                           "options": False, "analyst_estimates": False}
    assert set(src.SOURCE_SPECS) == set(runner.source_switches(cfg))
    assert not set(src.SOURCE_SPECS) & set(PM_TOOL_SPECS)
    prompt = (d.REPO / cfg["prompt_path"]).read_text()
    assert all(f"`{name}`" in prompt for name in src.SOURCE_SPECS)


@pytest.mark.parametrize("bad", [{"short_intrest": True}, {"options": "false"},
                                 {"options": {"why_off": "x"}}, {"options": 0}])
def test_a_switch_that_says_nothing_clear_stops_the_desk_before_it_spends(root, closes, bad,  # noqa: F811
                                                                         monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    p = root / runner.CONFIG_REL
    cfg = json.loads(p.read_text())
    cfg["sources"] = bad if isinstance(next(iter(bad.values())), dict) else {
        k: {"on": v} for k, v in bad.items()}
    p.write_text(json.dumps(cfg))
    st, sess, lines = d._run(root, closes, make_call=True)
    assert st["status"] == "error:config" and sess.bodies == []
    assert next(iter(bad)) in lines[-1]


def test_off_is_absent_and_on_without_data_is_named(root, closes):  # noqa: F811
    _sources(root, short_interest=False, insider_trades=False, options=False,
             analyst_estimates=False)
    st, _, _ = d._run(root, closes)
    assert not set(src.SOURCE_SPECS) & {*st["tools"], *st["tools_unavailable"]}
    _sources(root, short_interest=True, insider_trades=True)
    st, _, _ = d._run(root, closes)
    assert {"short_interest", "insider_trades"} <= set(st["tools_unavailable"])
    assert not {"options", "analyst_estimates"} & {*st["tools"], *st["tools_unavailable"]}
    d._short_file(root, {})
    st, _, _ = d._run(root, closes)
    assert "short_interest" in st["tools"] and "short_interest" not in st["tools_unavailable"]


def test_a_config_from_before_the_switches_has_none_of_them():
    assert runner.source_switches({}) == {}


def test_options_and_estimates_exist_for_today_only(root, closes, monkeypatch):  # noqa: F811
    monkeypatch.setattr(runner, "_option_rows", lambda root, now: lambda sym, px: None)
    monkeypatch.setenv(src.AV_KEY_ENV, KEY)
    _sources(root, options=True, analyst_estimates=True)
    st, _, _ = d._run(root, closes)
    assert {"options", "analyst_estimates"} <= set(st["tools"])
    st, _, _ = d._run(root, closes, as_of="2026-11-25")          # a look back
    assert {"options", "analyst_estimates"} <= set(st["tools_unavailable"])
    monkeypatch.setenv(src.AV_KEY_ENV, " ")                      # an empty secret is no key
    st, _, _ = d._run(root, closes)
    assert "analyst_estimates" in st["tools_unavailable"]


def test_a_broken_source_is_named_and_does_not_stop_the_desk(root, closes):  # noqa: F811
    d._short_file(root, {}).write_bytes(b"not a parquet file")
    st, _, lines = d._run(root, closes)
    assert st["status"] == "dry_run" and "short_interest" in st["tools_unavailable"]
    assert any("source short_interest could not be read" in ln for ln in lines)


def test_injecting_the_sec_reader_never_leaves_the_insider_reader_on_the_network(root, closes):  # noqa: F811
    (root / "data/macro_data/alt").mkdir(parents=True)
    (root / runner.TICKER_MAP_REL).write_text(json.dumps(
        {"data": {"0": {"cik_str": CIK, "ticker": "AAA"}}}))
    st, _, _ = d._run(root, closes, sec_get_json=lambda url: {})
    assert "fundamentals" in st["tools"] and "insider_trades" in st["tools_unavailable"]
    st, _, _ = d._run(root, closes, sec_get_json=lambda url: {}, sec_get_text=lambda url: None)
    assert "insider_trades" in st["tools"]


def test_a_new_name_must_be_looked_up_and_the_filed_call_says_what_was_on(root, closes,  # noqa: F811
                                                                          monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key")
    d._short_file(root, {}, {"symbolCode": "CCC"})
    book = d._final(d._reply([d._pos("AAA", 0.2), d._pos("CCC", 0.1)]))
    look = d._tool_turn("price_stats", "short_interest")
    for block in look["content"][1:]:
        block["input"] = {"tickers": ["AAA", "CCC"]}
    st, sess, _ = d._run(root, closes, [book, look, book], make_call=True)
    assert st["status"] == "ok" and "short_interest" in {t["name"] for t in sess.bodies[0]["tools"]}
    sent_back = sess.bodies[1]["messages"][-1]["content"]
    assert "price_stats, short_interest before it goes" in sent_back
    assert "AAA: price_stats, short_interest" in sent_back
    prov = json.loads(Path(st["call_path"]).read_text())["provenance"]
    assert prov["research_gaps"] == {} and prov["sources_on"] == ["insider_trades",
                                                                  "short_interest"]
    assert prov["sources_with_data"] == ["short_interest"]
    raw = json.loads(Path(st["raw_path"]).read_text())
    answer = next(r for r in raw["tool_results"] if r["tool"] == "short_interest")
    assert json.loads(answer["result"])["rows"][1]["symbol"] == "CCC"       # kept beside the call


def test_nothing_found_is_an_answer_and_not_data(tmp_path):
    yes = {"short_interest": (_short(tmp_path, {}), {"tickers": ["AAA", "ZZZ"]}),
           "insider_trades": (_insiders([_form4(_tx(code="G"))])[0], {"ticker": "AAA"}),
           "options": (_options(_Alpaca()), {"ticker": "AAA"}),
           "analyst_estimates": (_AV({"symbol": "AAA", "estimates": [_period("2026-12-31")]}).tool(),
                                 {"ticker": "AAA"})}
    no = {"short_interest": (_short(tmp_path, {}), {"tickers": ["ZZZ"]}),
          "insider_trades": (_insiders([])[0], {"ticker": "AAA"}),          # nobody filed
          "options": (_options(_Alpaca()), {"ticker": "BRK.B"}),
          "analyst_estimates": (_AV().tool(), {"ticker": "AAA"})}

    def answered(which):
        return [{"tool": n, "is_error": False, "result": json.dumps(read(inp))}
                for n, (read, inp) in which.items()]

    names = set(src.SOURCE_SPECS)
    said = runner.pm_service.sources_with_data
    assert said(answered(yes), names) == sorted(names) and said(answered(no), names) == []
    whole = answered(yes)
    broken = [{**r, "is_error": True} for r in whole] + [{**r, "result": r["result"][:40]}
                                                         for r in whole] + [{}]
    assert said(broken, names) == []                             # and it never raises
    assert said(whole, {"options"}) == ["options"]


def test_ask_prints_what_every_tool_says_about_one_stock_and_spends_nothing(root, closes):  # noqa: F811
    """The check a person makes by hand before the desk is switched on."""
    d._short_file(root, {})
    st, _, lines = d._run(root, closes, ask="aaa")
    said = {ln.split("(aaa): ")[0].split()[-1]: ln.split("(aaa): ", 1)[1]
            for ln in lines if "(aaa): " in ln}
    assert st["status"] == "dry_run" and {"price_stats", "price_history",
                                          "short_interest"} <= set(said)
    assert json.loads(said["short_interest"])["rows"][0]["shares_short"] == 1_100_000
    assert json.loads(said["price_stats"])
    assert not (root / "data/intel/pm_desk/raw").exists()
    with pytest.raises(SystemExit):
        runner.main(["--ask", "AAA", "--call", "--root", str(root)])


def test_the_tool_list_is_the_desks_own_plus_what_is_switched_on():
    extra = {"options": ExtraTool(src.SOURCE_SPECS["options"], lambda inp: {}),
             "short_interest": ExtraTool(src.SOURCE_SPECS["short_interest"])}
    tools = build_pm_tools(_data(extra=extra))
    assert "options" in {t["name"] for t in tools.specs()}
    assert "short_interest" in unavailable_tools(tools) and "options" not in unavailable_tools(tools)
    for spec in src.SOURCE_SPECS.values():
        assert spec["input_schema"]["additionalProperties"] is False


# ── the same picks without the stops ───────────────────────────────────────────
D0 = "2026-11-06"                                            # a Friday; calls start on 11-09


def _crash(closes, sym="BBB", on="2026-11-11", to=0.7):
    out = dict(closes)
    x = out[sym].copy()
    x[x.index >= pd.Timestamp(on)] = float(x[pd.Timestamp(D0)]) * to
    out[sym] = x
    return out


def _both(calls, closes, upto=AS_OF, **kw):
    return (pm_book.replay(calls, closes, upto=upto, **kw),
            pm_book.replay(calls, closes, upto=upto, stops=False, **kw))


def test_with_no_stop_hit_the_two_books_are_the_same_book(closes):  # noqa: F811
    calls = [d._stamped(D0, [d._pos("AAA", 0.2), d._pos("CCC", 0.2)], closes),
             d._stamped("2026-11-13", [d._pos("AAA", 0.2), d._pos("DDD", 0.1)], closes)]
    book, free = _both(calls, closes)
    pd.testing.assert_series_equal(book.nav, free.nav)
    assert [c["symbol"] for c in free.closed] == ["CCC"] and free.closed[0]["reason"] == "sold"


def test_a_stopped_name_is_kept_until_its_review_date_and_then_sold(closes):  # noqa: F811
    px = _crash(closes)                                      # BBB falls 30 % on Wednesday 11-11
    first = d._stamped(D0, [d._pos("AAA", 0.2), d._pos("BBB", 0.2, review="2026-11-19")], px)
    after = d._stamped("2026-11-11", [d._pos("AAA", 0.2)], px)      # it may not list BBB
    book, free = _both([first, after], px, upto="2026-11-19")
    assert [(c["symbol"], c["reason"], c["exit_date"]) for c in book.closed] == [
        ("BBB", "stop", "2026-11-12")]
    held = {p["symbol"]: p for p in free.positions}
    assert set(held) == {"AAA", "BBB"} and held["BBB"]["status"] == "open"
    assert free.closed == [] and free.pending_stops == {}
    # both books topped it up at the close it fell on: a stop is seen at a close, not before
    assert held["BBB"]["weight"] == pytest.approx(0.2, abs=0.002)
    # it recovers: the stop sold at the bottom, the other book did not
    px["BBB"] = px["BBB"].copy()
    px["BBB"][px["BBB"].index >= pd.Timestamp("2026-11-16")] = float(px["BBB"][pd.Timestamp(D0)])
    book, free = _both([first, after], px, upto="2026-11-20")
    assert free.nav.iloc[-1] - book.nav.iloc[-1] == pytest.approx(0.94 * 0.2 * (1 / 0.7 - 1),
                                                                  abs=0.002)
    assert [(c["symbol"], c["reason"], c["exit_date"]) for c in free.closed] == [
        ("BBB", "sold", "2026-11-20")]                       # the session after its review date


def test_a_name_the_desk_itself_drops_is_sold_in_both_books(closes):  # noqa: F811
    first = d._stamped(D0, [d._pos("AAA", 0.2), d._pos("BBB", 0.2)], closes)
    after = d._stamped("2026-11-10", [d._pos("AAA", 0.2)], closes)
    px = _crash(closes, on="2026-11-12")                     # it falls after it was sold
    book, free = _both([first, after], px)
    assert [c["exit_date"] for c in free.closed] == [c["exit_date"] for c in book.closed] == [
        "2026-11-11"]


def test_a_name_the_desk_dropped_before_a_pause_is_sold_after_it(closes):  # noqa: F811
    """It falls through its stop while the pause holds the book still. The desk had already
    chosen to sell it, so the stop is not why it left (the reviewer's one random case in 1,377)."""
    px = _crash(closes, on="2026-11-12")
    first = d._stamped(D0, [d._pos("AAA", 0.2), d._pos("BBB", 0.2)], closes)
    drop = d._stamped("2026-11-10", [d._pos("AAA", 0.2)], closes)
    later = d._stamped("2026-11-17", [d._pos("AAA", 0.2)], px)               # left out again
    for calls in ([first, drop], [first, drop, later]):
        book, free = _both(calls, px, upto="2026-11-20", halted=[("2026-11-10", "2026-11-17")])
        assert [(c["symbol"], c["reason"]) for c in book.closed] == [("BBB", "stop")]
        assert [(c["symbol"], c["reason"], c["exit_date"]) for c in free.closed] == [
            ("BBB", "sold", "2026-11-18")]


def test_a_listed_name_keeps_its_weight_and_a_new_listing_starts_again(closes):  # noqa: F811
    px = _crash(closes)
    first = d._stamped(D0, [d._pos("BBB", 0.2)], px)
    book, free = _both([first], px, upto="2026-11-13")       # the call in force still lists it
    assert book.positions == [] and [p["symbol"] for p in free.positions] == ["BBB"]
    assert free.positions[0]["weight"] == pytest.approx(0.2, abs=0.002)     # topped up to target
    again = d._stamped("2026-11-19", [d._pos("BBB", 0.1)], px)              # after the cool-off
    drop = d._stamped("2026-11-24", [], px, no_position_reason="the thesis is spent")
    _, free = _both([first, again], px, upto="2026-11-20")
    assert free.positions[0]["weight"] == pytest.approx(0.1, abs=0.002)
    _, free = _both([first, again, drop], px, upto="2026-11-25")
    assert free.positions == [] and free.closed[-1]["exit_date"] == "2026-11-25"


def test_kept_names_are_left_alone_and_the_call_is_fitted_around_them(closes):  # noqa: F811
    px = _crash(closes)
    for i in range(5):
        px[f"E{i}"] = d._series(30.0 + i, 0.0)
    first = d._stamped(D0, [d._pos("BBB", 0.2)] + [d._pos(f"E{i}", 0.10) for i in range(5)], px)
    after = d._stamped("2026-11-11", [d._pos(f"E{i}", 0.2) for i in range(5)], px)      # all of it
    book, free = _both([first, after], px, upto="2026-11-18")
    w = {p["symbol"]: p["weight"] for p in free.positions}
    assert w["BBB"] == pytest.approx(0.2, abs=0.001)         # untouched
    assert all(w[f"E{i}"] == pytest.approx(0.16, abs=0.001) for i in range(5))      # 0.2 x 0.8
    assert free.cash_weight == pytest.approx(0.0, abs=1e-6)
    assert sum(p["weight"] for p in book.positions) == pytest.approx(1.0, abs=0.001)
    # and nothing is traded again on a flat day: one round of costs, not one a session
    assert free.nav.iloc[-1] == pytest.approx(free.nav.iloc[-2], abs=1e-6)


def test_a_pause_and_a_stale_call_hold_the_book_without_stops_still(closes):  # noqa: F811
    px = _crash(closes)
    first = d._stamped(D0, [d._pos("AAA", 0.2), d._pos("BBB", 0.2)], px)
    book, free = _both([first], px, halted=[("2026-11-10", None)])
    assert [c["reason"] for c in book.closed] == ["stop"] and free.closed == []
    assert {p["symbol"] for p in free.positions} == {"AAA", "BBB"}
    book, free = _both([first], px, upto="2026-12-04")       # the call is 28 days old
    assert free.stale_call and {p["symbol"] for p in free.positions} == {"AAA", "BBB"}


# ── ...in the daily row ────────────────────────────────────────────────────────
desk = s.root                                                # the step tests' own app root


def _step_prices():
    px = s._prices()
    x = px["S38"].copy()
    x[x.index >= pd.Timestamp("2026-12-01")] *= 0.75          # through its 15 % stop
    px["S38"] = x
    return px


def test_the_daily_row_carries_the_book_without_its_stops(desk):
    px = _step_prices()
    s._day(desk, closes=px)
    row, = s._rec(desk)
    assert row["no_stops"] == row["book"] == 1.0
    for n in (1, 2, 3, 4):                                    # stopped on 12-01, sold on 12-02
        got, _, _ = s._day(desk, now=s._later(n), closes=px,
                           replies=[s._book("S39")] * 2 if n > 1 else None)
    rows = s._rec(desk)
    assert [r["as_of"] for r in rows][-1] == "2026-12-03"
    assert all("no_stops" in r and "no_stops_filled" not in r for r in rows)
    assert got["stops_fired"] == 1 and got["no_stops"] == rows[-1]["no_stops"] != got["book"]
    line = step.step_line(got)
    assert f"without its stops {got['no_stops'] - 1:+.2%} (1 fired)" in line
    # the desk's rules never read it
    assert got["behind_points"] == pytest.approx(100 * (got["bench"] - got["book"]), abs=0.02)


def test_a_book_without_stops_that_cannot_be_valued_costs_only_its_own_value(desk, monkeypatch):
    s._day(desk)
    real = pm_book.replay

    def replay(*a, stops=True, **kw):
        if not stops:
            raise ValueError("no closes for a kept name")
        return real(*a, stops=stops, **kw)

    monkeypatch.setattr(pm_book, "replay", replay)
    got, _, _ = s._day(desk, now=s._later(1))
    assert got["status"] == "running" and got["no_stops"] is None
    assert "no_stops" not in s._rec(desk)[-1] and "without its stops" not in step.step_line(got)
    assert [p for p in got["problems"] if "the book without stops: no closes" in p]
    monkeypatch.setattr(pm_book, "replay", real)
    got, _, _ = s._day(desk, now=s._later(2))                 # filled in, and marked
    before = s._rec(desk)[-2]
    assert before["no_stops"] == before["book"] and before["no_stops_filled"] is True


def test_a_correction_names_every_value_it_changed():
    rows = [{"as_of": "2026-12-01", "book": 1.0, "no_stops": 1.0, "bench": 1.0}]
    said = step.correct(rows, {"book": {"2026-12-01": 1.01}, "bench": {"2026-12-01": 1.0},
                               "no_stops": {"2026-12-01": 1.2}})
    assert "book on 2026-12-01 by 0.0100, no_stops on 2026-12-01 by 0.2000" in said
    assert rows[0]["book_first"] == 1.0 and "bench_first" not in rows[0]


# ── the reports ────────────────────────────────────────────────────────────────
def test_the_report_shows_the_comparison_the_use_of_each_source_and_a_new_cohort(root, closes):  # noqa: F811
    px = _crash(closes)
    first = d._stamped(D0, [d._pos("AAA", 0.2), d._pos("BBB", 0.2)], px)
    after = d._stamped("2026-11-13", [d._pos("AAA", 0.2)], px)
    daily = d._stamped("2026-11-16", [d._pos("AAA", 0.2)], px, mode="daily_check")
    for call, tools, on in ((first, ["short_interest"], ["insider_trades", "short_interest"]),
                            (after, [], ["insider_trades", "short_interest"]),
                            (daily, ["insider_trades"], ["insider_trades", "options",
                                                         "short_interest"])):
        call["provenance"].update(sources_on=on, sources_with_data=tools, tool_trace=[
            {"tool": t, "input": {}, "is_error": False, "n_results": 1, "reason": None}
            for t in tools])
        runner.pm_service.persist_call(call, str(root / "data/intel/pm_desk/calls"))
    lines = []
    got = runner.report(root, closes=px, out=lines.append)
    assert got["stops_fired"] == 1
    assert got["return_without_stops"] == pytest.approx(got["book_return"], abs=0.01)
    # [weekly reviews used in, weekly reviews on in, calls with data on a named stock]
    assert got["source_use"] == {"insider_trades": [0, 2, 1], "short_interest": [1, 2, 1],
                                 "options": [0, 0, 0]}
    assert any("insider_trades: used in 0 of 2 weekly reviews — UNUSED, data on a named stock in "
               "1 call(s)" in ln for ln in lines)
    assert any("options: used in 0 of 0 weekly reviews, NO DATA YET" in ln for ln in lines)
    change, = got["cohort_changes"]
    assert change.startswith("2026-11-16: sources") and "options" in change
    assert any("NEW COHORT from 2026-11-16" in ln for ln in lines)
