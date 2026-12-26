"""`portfolio_call/v1` — what the PM desk's model hands back: a whole target book.

One call is the COMPLETE portfolio the model wants held from the next session on:
0 to 15 long positions, each with a thesis and a way out, and whatever is left over
in cash. It is not a list of trades — the constructor works out the trades — so a
call always says what the book IS, and a name left out of the list is a name sold.

Design rules, each one a lesson from the existing desks:
  * EVERY position carries an exit (`thesis_schema`'s rule: a position without a
    way to die is a story). Here the exit has three parts: a stop the system
    applies by rule every day with no model call, a hard date by which the thesis
    is re-read, and the model's own statement of what would prove it wrong.
  * CASH IS DERIVED, never stated. Asking a model for weights AND a cash figure
    that must add to 1 voids good calls on arithmetic. The weights must sum to at
    most 1; the rest is cash.
  * Holding nothing is allowed but must be explained (`no_position_reason`) — the
    analyst once emitted no actions for 15 days and the record could not tell a
    decision from a dead channel (T-329c).
  * `entry_ref_price` / `entry_ref_date` are SYSTEM-STAMPED by pm_service from the
    price panel. The model never writes them; the service strips whatever it sends.

Validation failure ⇒ NO call is filed (the raw reply is archived).
"""
from __future__ import annotations

import datetime as _dt
from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from intelligence.analyst.note_schema import Provenance, Usage

SCHEMA_VERSION = "portfolio_call/v1"
MAX_POSITIONS = 15
MAX_WEIGHT = 0.20                 # per name
MIN_STOP, MAX_STOP = 0.05, 0.50   # a stop tighter than 5% is noise; looser than 50% is none
MAX_HORIZON_DAYS = 730
_SYM = r"^[A-Z][A-Z0-9.\-]{0,9}$"
MODES = ("weekly_review", "daily_check")


class ExitRule(BaseModel):
    """How this position ends. All three parts are required."""
    model_config = ConfigDict(extra="forbid")
    stop_loss_pct: float = Field(
        ge=MIN_STOP, le=MAX_STOP,
        description="exit when the close falls this fraction below the entry "
                    "reference price; applied by rule every day, no model call")
    review_by: str = Field(description="hard date the thesis is re-read, YYYY-MM-DD")
    invalidation: str = Field(min_length=10, max_length=600,
                              description="what would prove the thesis wrong")

    @field_validator("review_by")
    @classmethod
    def _date(cls, v: str) -> str:
        _dt.date.fromisoformat(v)
        return v


class Position(BaseModel):
    model_config = ConfigDict(extra="forbid")
    symbol: str = Field(pattern=_SYM)
    target_weight: float = Field(gt=0.0, le=MAX_WEIGHT)
    thesis: str = Field(min_length=20, max_length=1500,
                        description="why this beats holding SPY over the horizon")
    entry_basis: str = Field(min_length=1, max_length=600,
                             description="why now, not just why this")
    exit: ExitRule
    horizon_days: int = Field(ge=5, le=MAX_HORIZON_DAYS)
    conviction: float = Field(ge=0.0, le=1.0)
    # system-stamped at filing; never model-authored (pm_service overwrites them)
    entry_ref_price: Optional[float] = Field(default=None, gt=0.0)
    entry_ref_date: Optional[str] = None


class PMProvenance(Provenance):
    """The analyst's stamp plus the new names that were bought without the required reading
    ({name: reads not made}; empty when there were none) and the extra sources that were
    switched on: with the model and the prompt, what makes this call's cohort. Those that said
    something about a named stock are in ``sources_with_data``."""
    research_gaps: Dict[str, List[str]] = Field(default_factory=dict)
    sources_on: List[str] = Field(default_factory=list)
    sources_with_data: List[str] = Field(default_factory=list)


class PortfolioCall(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: Literal["portfolio_call/v1"] = "portfolio_call/v1"
    as_of: str = Field(description="the last completed session the call saw, YYYY-MM-DD")
    mode: Literal[MODES]  # type: ignore[valid-type]
    market_view: str = Field(min_length=20, max_length=3000)
    positions: List[Position] = Field(max_length=MAX_POSITIONS)
    changes: str = Field(default="", max_length=2000,
                         description="what changed against the previous call, and why")
    no_position_reason: Optional[str] = Field(default=None, max_length=1000)
    suspected_prompt_injection: bool = False
    provenance: PMProvenance
    usage: Usage

    @field_validator("as_of")
    @classmethod
    def _as_of_date(cls, v: str) -> str:
        _dt.date.fromisoformat(v)
        return v

    @model_validator(mode="after")
    def _coherent(self) -> "PortfolioCall":
        syms = [p.symbol for p in self.positions]
        if len(set(syms)) != len(syms):
            raise ValueError("a symbol appears twice in positions")
        gross = sum(p.target_weight for p in self.positions)
        if gross > 1.0 + 1e-9:
            raise ValueError(f"weights sum to {gross:.3f} > 1.0 (long-only, no leverage)")
        if not self.positions and not (self.no_position_reason or "").strip():
            raise ValueError("an empty book needs no_position_reason")
        as_of = _dt.date.fromisoformat(self.as_of)
        for p in self.positions:
            rb = _dt.date.fromisoformat(p.exit.review_by)
            if rb <= as_of:
                raise ValueError(f"{p.symbol}: review_by {p.exit.review_by} must be after as_of")
            if rb > as_of + _dt.timedelta(days=p.horizon_days + 30):
                raise ValueError(f"{p.symbol}: review_by is beyond the horizon (+30d)")
        return self

    @property
    def cash_weight(self) -> float:
        return round(max(0.0, 1.0 - sum(p.target_weight for p in self.positions)), 6)


def validate_portfolio_call(payload: dict) -> "tuple[Optional[PortfolioCall], Optional[str]]":
    """Independent local re-validation; never raises. (None, reason) ⇒ no call filed."""
    try:
        return PortfolioCall.model_validate(payload), None
    except Exception as e:   # noqa: BLE001
        lines = str(e).splitlines()
        # pydantic's first line is the error count; the second names the field
        return None, " | ".join(x.strip() for x in lines[1:3])[:300] or str(e)[:300]
