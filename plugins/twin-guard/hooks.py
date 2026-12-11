"""Hermes hook and middleware callbacks for twin-guard (TWIN-TDD-001, 2.2).

Every callback is wrapped by ``guarded`` so an internal error fails closed:
Hermes 0.19.0 skips a callback that raises (TWIN-EVAL-001, 4.7), which would
otherwise switch the layer off. Callbacks accept ``**_`` because Hermes passes
extra keyword arguments (ids, telemetry fields).
"""

import functools
import json
import logging

from . import addresses, gate, label, sanitizer, sidecar

log = logging.getLogger("twin_guard")

ERROR_MARKER = "__twin_guard_error__"
WITHHELD = "[twin-guard: result withheld after an internal error]"
SUMMARY_MAX = 300


def block(message):
    return {"action": "block", "message": f"twin-guard: {message}"}


def guarded(fallback):
    """Wrap a callback so any Exception returns ``fallback(exc)`` instead."""
    def wrap(fn):
        @functools.wraps(fn)
        def inner(*args, **kwargs):
            try:
                return fn(*args, **kwargs)
            except Exception as exc:  # noqa: BLE001 (fail closed on anything)
                log.error("twin-guard %s failed: %r", fn.__name__, exc)
                return fallback(exc)
        return inner
    return wrap


def _addresses(meta, args):
    """Yield (ok, value) for each address argument the tool's metadata names."""
    for name in meta.get("address_args", ()) if meta else ():
        value = args.get(name)
        if value is None:
            continue
        values = [value] if isinstance(value, str) else value
        if not isinstance(values, list):
            yield False, repr(value)
            continue
        for item in values:
            yield isinstance(item, str), item if isinstance(item, str) else repr(item)


class Guard:
    """twin-guard's runtime state: configuration, seen sets, pending sidecars."""

    def __init__(self, config):
        self.config = config
        self.seen = {}          # session_id -> seen-address mapping
        self.pending = {}       # tool_call_id -> sidecar dict

    def seen_for(self, session_id):
        return self.seen.get(session_id, addresses.empty())

    def remember(self, session_id, url, origin):
        self.seen[session_id] = addresses.add(self.seen_for(session_id), url, origin)

    # llm_request middleware: offer the sidecar on every tool
    def llm_request(self, request=None, **_):
        return {"request": sidecar.add_to_request(request)}

    # tool_request middleware: strip the sidecar, keep it for pre_tool_call
    def tool_request(self, tool_name="", args=None, tool_call_id="", **_):
        clean, side = sidecar.split(args)
        if side is not None and tool_call_id:
            self.pending[tool_call_id] = side
        return {"args": clean}

    def pre_tool_call(self, tool_name="", args=None, tool_call_id="",
                      session_id="", **_):
        side = self.pending.pop(tool_call_id, None) if tool_call_id else None
        if not isinstance(args, dict):
            return block(f"{tool_name}: arguments are not an object")
        if ERROR_MARKER in args:
            return block(f"{tool_name}: argument check failed")
        if sidecar.KEY in args:
            return block(f"{tool_name}: sidecar was not removed")
        meta = self.config["tools"].get(tool_name)
        seen = self.seen_for(session_id)
        violations, shown = [], []
        for ok, url in _addresses(meta, args):
            shown.append(url)
            if not ok or not addresses.is_allowed(seen, url):
                violations.append(f"address not seen: {url}")
        confidence = side.get("confidence") if side else None
        decision = gate.resolve(
            violations, gate.decide(dict(meta) if meta else None, confidence,
                                    self.config["budget"]))
        if decision is gate.Decision.BLOCK:
            return block(f"{tool_name}: " + "; ".join(violations))
        if decision is gate.Decision.ALLOW:
            return None
        return {"action": "approve",
                "message": self._approval_text(tool_name, meta, side, shown)}

    def _approval_text(self, tool_name, meta, side, shown):
        why = ("tool metadata unknown" if meta is None
               else "not reversible, free and reaching no one"
               if not gate.is_low_risk(dict(meta), self.config["budget"])
               else "model is not sure")
        parts = [f"twin-guard: approval needed for {tool_name} ({why})."]
        if side and isinstance(side.get("summary"), str):
            summary = sanitizer.sanitize(side["summary"])[:SUMMARY_MAX]
            parts.append(f"Model's summary (untrusted): {summary}")
        for url in shown:
            parts.append(f"Address: {url}")
        return "\n".join(parts)

    # pre_llm_call: addresses in the principal's own message (origin "principal")
    def pre_llm_call(self, session_id="", user_message=None, **_):
        for url in addresses.find_in_text(sanitizer.sanitize(user_message or "")
                                          if isinstance(user_message, str) else ""):
            self.remember(session_id, url, "principal")
        return None

    # post_tool_call: search results and page links (origins "search", "link")
    def post_tool_call(self, tool_name="", result=None, session_id="",
                       status="", **_):
        meta = self.config["tools"].get(tool_name)
        seeds = meta.get("seeds") if meta else None
        if seeds is None or status in ("blocked", "error") or not isinstance(result, str):
            return None
        try:
            data = json.loads(result)
        except ValueError:
            return None
        if seeds == "search":
            web = data.get("data", {}).get("web", []) if isinstance(data, dict) else []
            for item in web if isinstance(web, list) else []:
                if isinstance(item, dict) and isinstance(item.get("url"), str):
                    self.remember(session_id, sanitizer.sanitize(item["url"]), "search")
        elif seeds == "links":
            pages = data.get("results", []) if isinstance(data, dict) else []
            for page in pages if isinstance(pages, list) else []:
                if not isinstance(page, dict) or page.get("error"):
                    continue
                url, content = page.get("url"), page.get("content")
                if not isinstance(url, str) or not isinstance(content, str):
                    continue
                for link in addresses.links_in_page(sanitizer.sanitize(url),
                                                    sanitizer.sanitize(content)):
                    self.remember(session_id, link, "link")
        return None

    def transform_tool_result(self, tool_name="", result=None, **_):
        if not isinstance(result, str):
            result = "" if result is None else str(result)
        return label.label(sanitizer.sanitize(result), f"tool:{tool_name}")


def config_error_block(message):
    """pre_tool_call used when configuration failed: block every call."""
    def pre_tool_call(tool_name="", **_):
        return block(f"configuration error, all tools blocked: {message}")
    return pre_tool_call


def wire(ctx, guard):
    """Register the guarded callbacks on a Hermes plugin context."""
    ctx.register_middleware("llm_request", guarded(lambda e: None)(guard.llm_request))
    ctx.register_middleware(
        "tool_request",
        guarded(lambda e: {"args": {ERROR_MARKER: True}})(guard.tool_request))
    ctx.register_hook(
        "pre_tool_call",
        guarded(lambda e: block("internal error; blocked"))(guard.pre_tool_call))
    ctx.register_hook("pre_llm_call", guarded(lambda e: None)(guard.pre_llm_call))
    ctx.register_hook("post_tool_call", guarded(lambda e: None)(guard.post_tool_call))
    ctx.register_hook(
        "transform_tool_result",
        guarded(lambda e: WITHHELD)(guard.transform_tool_result))
