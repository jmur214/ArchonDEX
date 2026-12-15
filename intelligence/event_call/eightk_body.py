"""T-304b — EDGAR 8-K body-text fetch (the second "when it lands" seam, now landed).

The 8-K panel gives item CODE + accession, not the filing BODY. This fetches the primary document's
text for a given (cik, accession), reusing the T-137 SEC etiquette (User-Agent + ≤8 req/s) and the T-237
`html_to_text`. FORWARD-ONLY is the CALLER's contract (the runner fetches bodies only for documents filed
today-forward — never a historical backfill, per `[NN-AI-GATE]`); this function is a plain fetch and does
not itself gate on date.

Chain: submissions/CIK.json → align accession → primaryDocument filename →
Archives/edgar/data/{cik}/{accession-no-dashes}/{primaryDocument} → html_to_text.

T-422 — THE PRESS-RELEASE EXHIBITS. The primary document of an 8-K is the cover form: for an
earnings filing it says, in one sentence, that "the press release ... is furnished herewith as
Exhibit 99.1", and the release itself is a separate document of the same filing.
``fetch_8k_exhibits`` reads those: the filing's document list from EDGAR's index-headers page,
then each EX-99.* document, through the same ``_get`` (same User-Agent, same redirect rule and
deadline, same rate sleep) and the same ``_html_to_text`` as the body. It never raises, and it
never reports a failure as an absence: "the filing has no EX-99" (``EX_NONE``) is said only
after the filing's own document list was fetched, parsed and found to hold the primary
document; anything less is ``EX_FAILED`` / ``EX_PARTIAL`` with a reason.
"""
from __future__ import annotations

import html as _html
import json
import re
import time
import urllib.error
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional

import requests

from core.sec_http import fetch

UA = {"User-Agent": "ArchonDEX research jsm13700@gmail.com"}   # T-137 etiquette
RATE_SLEEP = 0.13                                              # ~7.7 req/s (< 10 req/s ceiling)
_MAX_CHARS = 60_000                                            # cap the body handed to one model call


def _html_to_text(html: str) -> str:
    try:
        from scripts.lazy_prices.similarity_t237 import html_to_text
        return html_to_text(html)
    except Exception:
        import re
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html or "")).strip()


FETCH_TIMEOUT_S = 15             # per attempt, in TOTAL (core/sec_http.py)
FETCH_ATTEMPTS = 2


def _get(url: str, *, json_: bool = False, session: Optional[requests.Session] = None):
    """GET from sec.gov: text (or JSON), or None. Through core/sec_http: the contact user
    agent never follows a redirect off sec.gov, and the timeout bounds the whole request
    (`requests`' bounds each read, so a trickling server could hold this step — which runs
    before the paper run's main state push — indefinitely). An explicit ``session`` is a
    test seam; it does not follow redirects either."""
    for i in range(FETCH_ATTEMPTS):
        try:
            if session is not None:
                r = session.get(url, headers=UA, timeout=FETCH_TIMEOUT_S, allow_redirects=False)
                if r.status_code == 404:
                    return None
                if r.status_code != 200:
                    raise OSError(f"HTTP {r.status_code}")
                return r.json() if json_ else r.text
            raw = fetch(url, UA, timeout=FETCH_TIMEOUT_S).decode("utf-8", errors="replace")
            return json.loads(raw) if json_ else raw
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return None
            time.sleep(RATE_SLEEP * (i + 1))
        except Exception:
            time.sleep(RATE_SLEEP * (i + 1))
        finally:
            time.sleep(RATE_SLEEP)
    return None


def _primary_document(cik: int, accession: str, *, session=None) -> Optional[str]:
    """Return the primaryDocument filename for `accession` from the company's submissions."""
    sub = _get(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", json_=True, session=session)
    if not sub:
        return None
    for block in (sub.get("filings", {}).get("recent", {}),):
        accs = block.get("accessionNumber", []); docs = block.get("primaryDocument", [])
        for a, d in zip(accs, docs):
            if a == accession:
                return d or None
    return None


def fetch_8k_text(cik, accession: str, *, primary_document: Optional[str] = None,
                  session: Optional[requests.Session] = None, max_chars: int = _MAX_CHARS) -> Optional[str]:
    """Fetch + de-HTML the 8-K primary document. Returns None if unavailable (caller treats as no-body).

    `cik`/`accession` from the 8-K panel row; `primary_document` may be supplied to skip the submissions
    lookup. FORWARD-ONLY is enforced by the caller (the runner), not here."""
    if cik is None or not accession:
        return None
    doc = primary_document or _primary_document(cik, accession, session=session)
    if not doc:
        return None
    acc_nodash = str(accession).replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc_nodash}/{doc}"
    html = _get(url, session=session)
    if html is None:
        return None
    text = _html_to_text(html)
    return text[:max_chars] if text else None


# ---- T-422: the press-release exhibits (EX-99.*) -------------------------------------------
# THE CAP: at most this many characters of exhibit text per filing, shared across its EX-99
# documents in filing order (EX-99.1, the release, first). Chosen from the measured replay of
# 2026-10-20 .. 11-30 (docs/Core/prompt_evolution_log.md, `event_interpreter/v3`): it holds
# the whole of the median release and the narrative, headline numbers and outlook of nearly
# every long one — what is cut is the back half of the financial tables — at a measured
# cost that keeps the event desk inside its share of the governed monthly budget.
EXHIBIT_MAX_CHARS = 30_000
# At most this many EX-99 documents are fetched per filing (a bank's 8-K can attach a dozen
# supplements); the rest are listed on the row as not read (`over_doc_limit`, `truncated`).
EXHIBIT_MAX_DOCS = 4

# Filing-level outcomes. NONE is said only of a document list that was fetched, parsed and
# found to hold the filing's primary document: a list that could not be read is FAILED.
EX_READ, EX_NONE, EX_PARTIAL, EX_FAILED = "read", "none", "partial", "failed"
# The run's time budget ran out part-way (review 2026-12-01): the read is not finished, so the
# runner DEFERS the document to its next run instead of calling it on half a filing.
EX_TIMED_OUT = "timed_out"
EX_FAILURES = frozenset({EX_PARTIAL, EX_FAILED, EX_TIMED_OUT})
# Per-exhibit outcomes.
DOC_READ = "read"                                        # fetched, text handed on
DOC_EMPTY = "empty"                                      # fetched, no readable text (images only)
DOC_FETCH_FAILED = "fetch_failed"                        # listed, and the GET failed
DOC_NOT_TEXT = "not_text"                                # listed, not an HTML/text document
DOC_UNSAFE_NAME = "unsafe_name"                          # a filename this module refuses to put in a URL
DOC_OVER_LIMIT = "over_doc_limit"                        # past EXHIBIT_MAX_DOCS: not fetched
DOC_OVER_CAP = "over_char_cap"                           # the character cap was spent: not fetched
_DOC_UNREAD_FAILURES = frozenset({DOC_FETCH_FAILED, DOC_NOT_TEXT, DOC_UNSAFE_NAME})

# EDGAR serves each document of a filing inside its SGML wrapper: "<DOCUMENT>\n<TYPE>EX-99.1\n
# <SEQUENCE>2\n<FILENAME>…\n<DESCRIPTION>…\n<TEXT>" before the HTML and "</TEXT>\n</DOCUMENT>"
# after it. Converted, the wrapper alone is 45-51 characters ("EX-99.1 2 udr-ex99d1.htm EX-99.1"),
# so an exhibit of nothing but images (UDR 0000074208-26-000090: one EX-99.1, 43 <img> tags)
# measured as a 45-character READ exhibit and a v3 call judged a deck it never saw (review
# 2026-12-01). The wrapper is stripped before anything is measured.
_SGML_HEAD = re.compile(r"\A\s*(?:<DOCUMENT>\s*)?(?:<(?:TYPE|SEQUENCE|FILENAME|DESCRIPTION)>"
                        r"[^\n<]*\s*)+(?:<TEXT>\s*)?", re.I)
_SGML_TAIL = re.compile(r"\s*</TEXT>\s*(?:</DOCUMENT>\s*)?\Z", re.I)
_IMG = re.compile(r"<img\b", re.I)
# An exhibit that carries images and less readable text than this is EMPTY: what it shows is
# in the images, which the model cannot see. (A real press release is thousands of
# characters; an image deck converts to a page number or a caption.)
MIN_TEXT_CHARS_BESIDE_IMAGES = 200


def strip_sgml_wrapper(raw: str) -> str:
    """The document without EDGAR's SGML wrapper (unchanged when it has none)."""
    return _SGML_TAIL.sub("", _SGML_HEAD.sub("", raw or "", count=1), count=1)

_EX99 = re.compile(r"EX-99(?:\.[0-9A-Z()\-]+)*", re.I)    # EX-99, EX-99.1, EX-99.01, EX-99.2 ...
_TEXT_SUFFIXES = (".htm", ".html", ".txt")
_SAFE_FILENAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._\-]{0,159}")
_DOC_BLOCK = re.compile(r"<DOCUMENT>(.*?)</DOCUMENT>", re.S | re.I)
_TAG = {k: re.compile(rf"<{k}>([^\n<]*)", re.I)
        for k in ("TYPE", "SEQUENCE", "FILENAME", "DESCRIPTION")}


def index_headers_url(cik, accession: str) -> str:
    """EDGAR's per-filing document list (SGML headers of every document, ~5 KB)."""
    acc = str(accession)
    return (f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{acc.replace('-', '')}/"
            f"{acc}-index-headers.html")


def parse_index_headers(page: str) -> List[Dict[str, Any]]:
    """The documents of one filing, in the order listed: ``{type, sequence, filename,
    description}`` each. ``[]`` when the page holds no document block (the caller treats that
    as a FAILED read, never as a filing without exhibits)."""
    out: List[Dict[str, Any]] = []
    for block in _DOC_BLOCK.findall(_html.unescape(page or "")):
        got = {k: (m.group(1).strip() if (m := rx.search(block)) else "")
               for k, rx in _TAG.items()}
        if not got["TYPE"] or not got["FILENAME"]:
            continue
        seq = got["SEQUENCE"]
        out.append({"type": got["TYPE"].upper(), "filename": got["FILENAME"],
                    "description": got["DESCRIPTION"][:200],
                    "sequence": int(seq) if seq.isdigit() else None})
    return out


def is_ex99(doc_type: str) -> bool:
    return bool(_EX99.fullmatch(str(doc_type or "").strip()))


@dataclass
class ExhibitDoc:
    """One EX-99 document of a filing: what it is, what became of it, and the text handed on."""
    ref: str                       # the filename in the filing
    type: str                      # "EX-99.1"
    sequence: Optional[int]
    description: str
    status: str                    # DOC_* above
    chars: Optional[int] = None    # full text length after conversion; None = not fetched
    chars_read: int = 0            # how much of it is handed to the model
    truncated: bool = False        # cut by the cap, or not fetched (document limit / cap spent)
    text: str = ""
    images: int = 0                # <img> tags in the document (0 when not fetched)

    def record(self) -> Dict[str, Any]:
        """The ledger's view: everything but the text."""
        return {"ref": self.ref, "role": "exhibit", "type": self.type,
                "sequence": self.sequence, "status": self.status, "chars": self.chars,
                "chars_read": self.chars_read, "truncated": self.truncated,
                "images": self.images}


@dataclass
class ExhibitRead:
    """What reading one filing's EX-99 exhibits came to (``fetch_8k_exhibits``)."""
    status: str                                   # EX_READ | EX_NONE | EX_PARTIAL | EX_FAILED
    reason: str = ""                              # why, for PARTIAL / FAILED
    documents: List[ExhibitDoc] = field(default_factory=list)
    # Unofficial copies (a PDF filed beside the HTML exhibit of the SAME type): not read,
    # not a failure — the text twin is the exhibit. Listed so the row says they were seen.
    copies: List[str] = field(default_factory=list)

    @property
    def fetch_failed(self) -> bool:
        return self.status in EX_FAILURES

    @property
    def truncated(self) -> bool:
        return any(d.truncated for d in self.documents)

    @property
    def chars_read(self) -> int:
        return sum(d.chars_read for d in self.documents)

    def reason_code(self) -> str:
        """The countable part of ``reason`` ("exhibit_fetch_failed", "index_fetch_failed")."""
        return self.reason.split(":", 1)[0].strip() or self.status


def _exhibit_failure(status: str, reason: str) -> ExhibitRead:
    return ExhibitRead(status, reason)


def fetch_8k_exhibits(cik, accession: str, *, primary_document: Optional[str] = None,
                      session: Optional[requests.Session] = None,
                      max_chars: int = EXHIBIT_MAX_CHARS,
                      max_docs: int = EXHIBIT_MAX_DOCS,
                      deadline: Optional[float] = None,
                      clock: Callable[[], float] = time.monotonic) -> ExhibitRead:
    """Read the EX-99.* exhibits of one 8-K. Never raises; every failure is a stated outcome.

    One GET for the document list, then one per EX-99 document (up to ``max_docs``), all
    through ``_get``. Each document loses EDGAR's SGML wrapper, then is ``_html_to_text`` as
    for the body; one with images and under ``MIN_TEXT_CHARS_BESIDE_IMAGES`` characters of text
    is EMPTY. ``max_chars`` is shared across the exhibits in filing order, each exhibit records
    its full length, the length handed on and whether it was cut, and once it is spent no
    further exhibit is fetched. ``deadline`` (a ``clock()`` reading) is checked before every
    GET; past it the read stops as ``EX_TIMED_OUT``."""
    try:
        return _fetch_8k_exhibits(cik, accession, primary_document=primary_document,
                                  session=session, max_chars=max_chars, max_docs=max_docs,
                                  deadline=deadline, clock=clock)
    except Exception as exc:   # noqa: BLE001 — a failure is a stated outcome, never a raise
        return _exhibit_failure(EX_FAILED, f"error: {type(exc).__name__}")


def _timed_out(deadline: Optional[float], clock: Callable[[], float]) -> bool:
    return deadline is not None and clock() > deadline


def _fetch_8k_exhibits(cik, accession: str, *, primary_document: Optional[str],
                       session: Optional[requests.Session], max_chars: int,
                       max_docs: int, deadline: Optional[float] = None,
                       clock: Callable[[], float] = time.monotonic) -> ExhibitRead:
    if cik is None or not accession:
        return _exhibit_failure(EX_FAILED, "no_accession: the row names no filing")
    if _timed_out(deadline, clock):
        return _exhibit_failure(EX_TIMED_OUT, "time_budget: the run's time budget ran out "
                                              "before the document list was fetched")
    page = _get(index_headers_url(cik, accession), session=session)
    if page is None:
        return _exhibit_failure(EX_FAILED, "index_fetch_failed: the filing's document list "
                                           "could not be fetched")
    docs = parse_index_headers(page)
    if not docs:
        return _exhibit_failure(EX_FAILED, "index_unparseable: no document listed on the "
                                           "filing's index page")
    names = {d["filename"] for d in docs}
    if primary_document and primary_document not in names:
        return _exhibit_failure(EX_FAILED, f"index_without_primary_document: "
                                           f"{primary_document} is not in the list")
    if not primary_document and not any(d["type"].startswith("8-K") for d in docs):
        return _exhibit_failure(EX_FAILED, "index_without_8k_document: no 8-K document "
                                           "in the list")
    ex = sorted((d for d in docs if is_ex99(d["type"])),
                key=lambda d: (d["sequence"] is None, d["sequence"] or 0))
    if not ex:
        return ExhibitRead(EX_NONE)
    # An unofficial copy — a non-text file (a PDF) of an exhibit TYPE that a text document of
    # the filing also carries — is the same exhibit twice. In the replay of 2026-10-20 .. 11-30
    # two filings attached PDF twins of every EX-99; read as "not text" they made a complete
    # read look partial. A non-text EX-99 with NO text twin is still an unread exhibit.
    text_types = {d["type"] for d in ex if d["filename"].lower().endswith(_TEXT_SUFFIXES)}
    copies = [d["filename"] for d in ex
              if not d["filename"].lower().endswith(_TEXT_SUFFIXES) and d["type"] in text_types]
    ex = [d for d in ex if d["filename"] not in copies]
    base = f"https://www.sec.gov/Archives/edgar/data/{int(cik)}/{str(accession).replace('-', '')}/"
    left = max(int(max_chars), 0)
    out: List[ExhibitDoc] = []
    for i, d in enumerate(ex):
        e = ExhibitDoc(ref=d["filename"], type=d["type"], sequence=d["sequence"],
                       description=d["description"], status=DOC_READ)
        if i >= max_docs:
            e.status, e.truncated = DOC_OVER_LIMIT, True
        elif left <= 0:
            # review 2026-12-01: once the cap is spent no further exhibit is fetched (an
            # 84,529-character EX-99.3 was downloaded and converted to hand on 0 of it)
            e.status, e.truncated = DOC_OVER_CAP, True
        elif not _SAFE_FILENAME.fullmatch(e.ref) or ".." in e.ref:
            e.status = DOC_UNSAFE_NAME
        elif not e.ref.lower().endswith(_TEXT_SUFFIXES):
            e.status = DOC_NOT_TEXT
        elif _timed_out(deadline, clock):
            out.append(e)
            return ExhibitRead(EX_TIMED_OUT, f"time_budget: the run's time budget ran out "
                                             f"before {e.ref} was fetched", out, copies)
        else:
            body = _get(base + e.ref, session=session)
            if body is None:
                e.status = DOC_FETCH_FAILED
            else:
                raw = strip_sgml_wrapper(body)
                text = _html_to_text(raw) or ""
                e.chars, e.images = len(text), len(_IMG.findall(raw))
                if not text.strip() or (e.images and
                                        len(text.strip()) < MIN_TEXT_CHARS_BESIDE_IMAGES):
                    e.status = DOC_EMPTY             # nothing the model can read
                else:
                    e.chars_read = min(len(text), left)
                    e.text = text[:e.chars_read]
                    e.truncated = e.chars_read < len(text)
                    left -= e.chars_read
        out.append(e)
    unread = [e for e in out if e.status in _DOC_UNREAD_FAILURES]
    if not unread:
        return ExhibitRead(EX_READ, "", out, copies)
    reason = "; ".join(sorted({f"exhibit_{e.status}: " + ", ".join(
        x.ref for x in unread if x.status == e.status) for e in unread}))
    got_any = any(e.status in (DOC_READ, DOC_EMPTY) for e in out)
    return ExhibitRead(EX_PARTIAL if got_any else EX_FAILED, reason, out, copies)
