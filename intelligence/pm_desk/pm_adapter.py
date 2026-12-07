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

Fail-LOUD: a non-200 or a missing key raises; the service records
``skipped:model_call_error`` and files nothing.
"""
from __future__ import annotations

import os
from typing import Any, Callable, Dict, List

import requests

from intelligence.analyst.anthropic_adapter import (
    _cost_usd, _refuse_live_call_under_pytest, load_settings)

CAP_MESSAGE = ("Tool-call budget reached; this call was not run. Write your final "
               "portfolio JSON now with what you have.")
EXTRA_HOPS = 3     # hops allowed after the cap (and for pause_turn) before giving up


def make_pm_call(tier_name: str = "pm", *, settings: Dict[str, Any] | None = None,
                 api_key_env: str = "ANTHROPIC_API_KEY",
                 session: "requests.Session | None" = None) -> Callable:
    """Build the PM desk's tool-loop call, bound to ``tiers.<tier_name>``.

        call(prompt_text, bundle_json, max_output_tokens, tools, execute, max_calls)
          -> {"text", "model_id_served", "usage", "n_tool_calls", "stopped",
              "stop_reason", "n_hops"}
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
        hop = 0
        for hop in range(1, int(max_calls) + EXTRA_HOPS + 2):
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
            resp = post(url, headers=headers, json=body, timeout=timeout)
            if resp.status_code != 200:
                raise RuntimeError(f"anthropic {resp.status_code}: {resp.text[:200]}")
            data = resp.json()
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
                messages.append({"role": "assistant", "content": content})
                continue
            tool_uses = [b for b in content if b.get("type") == "tool_use"]
            if stop_reason != "tool_use" or not tool_uses:
                text = "".join(b.get("text", "") for b in content if b.get("type") == "text")
                return {"text": text, "model_id_served": served, "usage": agg,
                        "n_tool_calls": n_tool_calls, "stopped": stopped,
                        "stop_reason": stop_reason, "n_hops": hop}
            # the assistant turn goes back UNCHANGED (thinking blocks included)
            messages.append({"role": "assistant", "content": content})
            results = []
            for tu in tool_uses:
                if n_tool_calls >= max_calls:
                    stopped = "max_calls"
                    results.append({"type": "tool_result", "tool_use_id": tu.get("id"),
                                    "content": CAP_MESSAGE, "is_error": True})
                    continue
                n_tool_calls += 1
                out, is_err = execute(tu.get("name", ""), tu.get("input", {}) or {})
                results.append({"type": "tool_result", "tool_use_id": tu.get("id"),
                                "content": out, "is_error": is_err})
            messages.append({"role": "user", "content": results})
        else:
            stopped = "loop_exhausted"
        # refusal or an exhausted loop: no answer text; the service files nothing
        return {"text": "", "model_id_served": served, "usage": agg,
                "n_tool_calls": n_tool_calls, "stopped": stopped,
                "stop_reason": stop_reason, "n_hops": hop}

    return call
