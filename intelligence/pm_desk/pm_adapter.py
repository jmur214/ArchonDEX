"""The PM desk's model transport — the Messages-API tool loop, by hand, raw REST.

Same seam and return shape as ``anthropic_adapter.make_agentic_call`` (so the service
and its tests look the same), and the same no-SDK choice (no new dependency). It is a
separate function, not an edit of that one, because the analyst A/B's transport must
not change under a running experiment.

What differs, and why:
  * the tier names a current frontier model and an EFFORT (``output_config.effort``).
    These models think adaptively by default; a thinking budget, ``temperature``,
    ``top_p``/``top_k`` and a forced ``tool_choice`` are all rejected with a 400, so
    none is sent;
  * the assistant turn is appended to the history UNCHANGED on every hop — thinking
    blocks included. Editing or dropping them invalidates the conversation;
  * the growing history is prompt-cached (top-level ``cache_control``), so each hop
    re-reads the earlier ones at the cache-read price;
  * at the tool-call cap the loop keeps the conversation well-formed: every requested
    tool still gets a ``tool_result`` (an error telling the model to answer now), and
    the tools stay on the request. The older adapter instead answered pending tool
    calls with a plain text turn and dropped the tools;
  * ``stop_reason`` "refusal" and "pause_turn" are handled, and the timeout is the
    tier's own (a reasoning call outlasts the 60 s the small-model tiers use).

  * a transient failure (429 / 5xx / 529, or a connection that never opened) is retried
    a bounded number of times — a loop of thirty paid hops must not be thrown away for
    one overloaded response. A read timeout is NOT retried: that request may have been
    billed, and a second one would pay for the hop twice;
  * the loop has a COST ceiling as well as a tool-call cap (``max_cost_usd``). The
    governor only checks a projection before the call; this is what bounds the call
    itself. Past the ceiling every further tool request is answered "answer now", and past
    ``HARD_COST`` times the ceiling no further request is sent at all.

Fail-LOUD: a missing key raises ``RuntimeError``; a failed request raises
``PMCallError``, which CARRIES what the earlier hops already cost so the service can
record it — a failed hop does not un-spend the ones before it.
"""
from __future__ import annotations

import os
import time
from typing import Any, Callable, Dict, List, Optional

import requests

from intelligence.analyst.anthropic_adapter import (
    _cost_usd, _refuse_live_call_under_pytest, load_settings)

CAP_MESSAGE = ("Tool-call budget reached; this call was not run. Write your final "
               "portfolio JSON now with what you have.")
TIME_GRACE_S = 180.0   # after the time limit: what is left for the model to write its answer
HARD_COST = 1.5    # x max_cost_usd: no request is sent past this, answer or not
EXTRA_HOPS = 3     # hops allowed after a cap (and for pause_turn) before giving up
RETRY_STATUS = (429, 500, 502, 503, 504, 529)
RETRY_WAITS = (5.0, 20.0)      # seconds before the first and second retry of one hop


class PMCallError(RuntimeError):
    """A request failed. ``usage`` is what the hops before it had already been billed;
    ``maybe_billed`` says the failed request itself may have been billed too (it was sent and
    no readable answer came back), which nothing here can price."""

    def __init__(self, message: str, *, usage: Dict[str, Any], n_tool_calls: int,
                 n_hops: int, model_id_served: str, maybe_billed: bool = False):
        super().__init__(message)
        self.usage = dict(usage)
        self.n_tool_calls = n_tool_calls
        self.n_hops = n_hops
        self.model_id_served = model_id_served
        self.maybe_billed = maybe_billed


def make_pm_call(tier_name: str = "pm", *, settings: Dict[str, Any] | None = None,
                 api_key_env: str = "ANTHROPIC_API_KEY",
                 session: "requests.Session | None" = None,
                 max_cost_usd: Optional[float] = None,
                 sleep: Optional[Callable[[float], None]] = None,
                 review: Optional[Callable[[str], Optional[str]]] = None,
                 max_seconds: Optional[float] = None,
                 clock: Optional[Callable[[], float]] = None) -> Callable:
    """Build the PM desk's tool-loop call, bound to ``tiers.<tier_name>``.

        call(prompt_text, bundle_json, max_output_tokens, tools, execute, max_calls)
          -> {"text", "model_id_served", "usage", "n_tool_calls", "stopped",
              "stop_reason", "n_hops"}

    ``stopped`` is "end_turn", "max_calls", "cost_cap" or "time_cap" (a cap was reached and
    the model was told to answer), or "refusal" / "loop_exhausted" (no answer text).

    ``max_seconds`` (T-450) bounds the call in time, because the scheduled job it runs in is
    killed at a fixed limit: past it every further tool request is answered "answer now", and
    no single request may wait beyond ``max_seconds`` + ``TIME_GRACE_S``.

    ``review(answer text)`` may send the first answer back ONCE with a message (the desk's
    own reading rule); an answer that came in under a cap is not sent back. The first
    answer is returned as ``first_text``; if the second round gives none, the first one
    stands, marked "review_unanswered".
    """
    cfg = settings or load_settings()
    api = cfg["api"]
    tier = cfg["tiers"][tier_name]
    url = api["base_url"].rstrip("/") + api["messages_path"]
    post = (session or requests).post
    timeout = tier.get("timeout_seconds", api.get("timeout_seconds", 60))

    def call(prompt_text: str, bundle_json: str, max_output_tokens: int,
             tools: List[Dict[str, Any]], execute: Callable[[str, dict], "tuple[str, bool]"],
             max_calls: int) -> Dict[str, Any]:
        _refuse_live_call_under_pytest(session)
        key = os.environ.get(api_key_env, "")
        if not key:
            raise RuntimeError(f"{api_key_env} not set")
        headers = {"x-api-key": key, "anthropic-version": api["anthropic_version"],
                   "content-type": "application/json"}
        messages: List[Dict[str, Any]] = [{"role": "user", "content": bundle_json}]
        agg = {"input_tokens": 0, "output_tokens": 0, "cost_usd": 0.0}
        served, n_tool_calls, stopped, stop_reason = tier["model_id"], 0, "end_turn", None
        hop, capped_hops = 0, 0
        first: Optional[str] = None                # the answer that was sent back, if one was
        unpriced = False                           # ...and the second request may be billed
        now = clock or time.monotonic
        began = now()

        def over_time() -> bool:
            return max_seconds is not None and now() - began >= float(max_seconds)

        def wait_at_most() -> float:
            """One request's timeout: the tier's own, or what is left of the hard end."""
            if max_seconds is None:
                return timeout
            return min(float(timeout),
                       float(max_seconds) + TIME_GRACE_S - (now() - began))

        def fail(message: str, maybe_billed: bool = False) -> PMCallError:
            return PMCallError(message, usage=agg, n_tool_calls=n_tool_calls, n_hops=hop,
                               model_id_served=served, maybe_billed=maybe_billed)

        def send(body: Dict[str, Any]):
            for wait in (*RETRY_WAITS, None):
                patience = wait_at_most()
                if patience <= 0:
                    raise fail("out of time before the model answered")
                try:
                    resp = post(url, headers=headers, json=body, timeout=patience)
                except requests.exceptions.ConnectionError as e:
                    if wait is None:
                        raise fail(f"anthropic connection failed: {type(e).__name__}") from e
                except requests.exceptions.RequestException as e:   # read timeout: no retry
                    raise fail(f"anthropic request failed: {type(e).__name__}", True) from e
                else:
                    if resp.status_code == 200:
                        return resp
                    if resp.status_code not in RETRY_STATUS or wait is None:
                        raise fail(f"anthropic {resp.status_code}: {resp.text[:200]}")
                (sleep or time.sleep)(wait)

        for hop in range(1, int(max_calls) + EXTRA_HOPS + 2):
            if max_cost_usd is not None and agg["cost_usd"] >= HARD_COST * float(max_cost_usd):
                stopped = "loop_exhausted"
                break
            body: Dict[str, Any] = {
                "model": tier["model_id"],
                "max_tokens": int(max_output_tokens or tier.get("max_output_tokens", 8000)),
                "system": prompt_text,
                "messages": messages,
                "cache_control": {"type": "ephemeral"},
            }
            if tools:
                body["tools"] = tools
            if tier.get("effort"):
                body["output_config"] = {"effort": tier["effort"]}
            try:
                data = send(body).json()
            except ValueError as e:                # a 200 whose body is not JSON
                if first is not None:
                    unpriced = True
                    break
                raise fail("anthropic 200 with an unreadable body", True) from e
            except PMCallError as e:
                if first is not None:              # a paid answer is in hand: keep it
                    unpriced = e.maybe_billed
                    break
                raise
            u = data.get("usage", {}) or {}
            # input_tokens is the uncached remainder; report everything the model read
            agg["input_tokens"] += (int(u.get("input_tokens", 0) or 0)
                                    + int(u.get("cache_creation_input_tokens", 0) or 0)
                                    + int(u.get("cache_read_input_tokens", 0) or 0))
            agg["output_tokens"] += int(u.get("output_tokens", 0) or 0)
            agg["cost_usd"] = round(agg["cost_usd"] + _cost_usd(u, tier), 6)
            served = data.get("model", served)
            stop_reason = data.get("stop_reason")
            content = data.get("content", []) or []
            if stop_reason == "refusal":
                stopped = "refusal"
                break
            if stop_reason == "pause_turn":        # resume: send the turn back as it is
                if content:                        # an empty assistant turn is a 400
                    messages.append({"role": "assistant", "content": content})
                continue
            tool_uses = [b for b in content if b.get("type") == "tool_use"]
            if stop_reason != "tool_use" or not tool_uses:
                text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
                over_cost = max_cost_usd is not None and agg["cost_usd"] >= float(max_cost_usd)
                if (review is not None and first is None and stop_reason == "end_turn"
                        and not over_cost and not over_time() and n_tool_calls < max_calls):
                    message = review(text)
                    if message:
                        first = text
                        messages.append({"role": "assistant", "content": content})
                        messages.append({"role": "user", "content": message})
                        continue
                return {"text": text, "first_text": first, "model_id_served": served,
                        "usage": agg, "n_tool_calls": n_tool_calls, "stopped": stopped,
                        "stop_reason": stop_reason, "n_hops": hop}
            # the assistant turn goes back UNCHANGED (thinking blocks included)
            messages.append({"role": "assistant", "content": content})
            over_cost = max_cost_usd is not None and agg["cost_usd"] >= float(max_cost_usd)
            results, capped = [], False
            for tu in tool_uses:
                late = over_time()
                if over_cost or late or n_tool_calls >= max_calls:
                    stopped = ("cost_cap" if over_cost else "time_cap" if late
                               else "max_calls")
                    capped = True
                    results.append({"type": "tool_result", "tool_use_id": tu.get("id"),
                                    "content": CAP_MESSAGE, "is_error": True})
                    continue
                n_tool_calls += 1
                out, is_err = execute(tu.get("name", ""), tu.get("input", {}) or {})
                results.append({"type": "tool_result", "tool_use_id": tu.get("id"),
                                "content": out, "is_error": is_err})
            messages.append({"role": "user", "content": results})
            capped_hops += capped
            if capped_hops > EXTRA_HOPS:           # told to answer, and still asking
                stopped = "loop_exhausted"
                break
        else:
            stopped = "loop_exhausted"
        if first is not None:                      # the second round gave no answer
            return {"text": first, "first_text": first, "model_id_served": served,
                    "usage": agg, "n_tool_calls": n_tool_calls,
                    "stopped": "review_unanswered", "stop_reason": "end_turn", "n_hops": hop,
                    "maybe_billed": unpriced}
        # refusal or an exhausted loop: no answer text; the service files nothing
        return {"text": "", "model_id_served": served, "usage": agg,
                "n_tool_calls": n_tool_calls, "stopped": stopped,
                "stop_reason": stop_reason, "n_hops": hop}

    return call
