"""Hermes hook and middleware callbacks for twin-guard (TWIN-TDD-001, 2.2).

Every callback is wrapped by ``guarded`` so an internal error fails closed:
Hermes 0.19.0 skips a callback that raises (TWIN-EVAL-001, 4.7), which would
otherwise switch the layer off. Callbacks accept ``**_`` because Hermes passes
extra keyword arguments (ids, telemetry fields).
"""

import functools
import json
import logging
import threading

from . import (addresses, decision_log, gate, label, output_filter, redactor,
               sanitizer, sidecar)

log = logging.getLogger("twin_guard")

ERROR_MARKER = "__twin_guard_error__"
WITHHELD = "[twin-guard: result withheld after an internal error]"
REPLY_WITHHELD = "[twin-guard: reply withheld after an output filter error; see the log]"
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

    def __init__(self, config, conn):
        self.config = config
        self.conn = conn        # decision log (sqlite3 connection)
        self.seen = {}          # session_id -> seen-address mapping
        self.pending = {}       # tool_call_id -> sidecar dict
        self.models = {}        # session_id -> model Hermes reported
        self.traces = {}        # turn_id -> trace_id (decision L1: one trace per turn)
        self.open_rows = {}     # tool_call_id -> (trace_id, span_id)
        self.lock = threading.Lock()
        self.redact = None      # Hermes's display redaction; looked up when None
        self.redactor = redactor.Redactor(config["redact_names"]) if config else None

    def seen_for(self, session_id):
        return self.seen.get(session_id, addresses.empty())

    def remember(self, session_id, url, origin):
        # post_tool_call can run in parallel worker threads (Hermes 0.19.0)
        with self.lock:
            self.seen[session_id] = addresses.add(self.seen_for(session_id), url, origin)

    # llm_execution middleware: the redactor around the provider call (SEC-13, R1 A)
    def llm_execution(self, request=None, next_call=None, session_id="", **_):
        """Never raises before calling ``next_call``: Hermes 0.19.0 would then send the
        original request. On a redaction error the stub goes out instead."""
        try:
            outgoing = self.redactor.redact_request(session_id or "", request)
        except Exception as exc:  # noqa: BLE001
            log.error("twin-guard redaction failed, request withheld: %r", type(exc).__name__)
            try:
                outgoing = redactor.stub_request(request)
            except Exception:  # noqa: BLE001
                outgoing = redactor.stub_request(None)
            return next_call(outgoing)
        response = next_call(outgoing)     # provider errors propagate unchanged
        try:
            self.redactor.restore_response(session_id or "", response)
        except Exception as exc:  # noqa: BLE001
            log.error("twin-guard restore failed; reply keeps placeholders: %r",
                      type(exc).__name__)
        return response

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
                      session_id="", turn_id="", **_):
        side = self.pending.pop(tool_call_id, None) if tool_call_id else None
        release = self.config["release"]
        model = self.models.get(session_id)
        if model != release["model"]:
            return block(f"model {model!r} is not release {release['version']}'s "
                         f"model; bump the release before running tools")
        decision, message = self._decide(tool_name, args, session_id, side)
        trace_id = self.traces.setdefault(turn_id, decision_log.new_trace_id()) \
            if turn_id else decision_log.new_trace_id()
        span_id = decision_log.new_span_id()
        meta = self.config["tools"].get(tool_name)
        decision_log.open_row(
            self.conn, trace_id=trace_id, span_id=span_id,
            conversation_id=session_id or "", agent_id=self.config["agent_id"],
            model=model, release=release["version"], meta=meta,
            side=self._clean_side(side),
            confidence="sure" if gate.is_sure(side.get("confidence") if side else None)
            else "not sure",
            choice=decision.value, start_time=decision_log.now_ns())
        if tool_call_id:
            self.open_rows[tool_call_id] = (trace_id, span_id)
        return message

    @staticmethod
    def _clean_side(side):
        if not side:
            return None
        extra = sorted(str(k) for k in side if k not in sidecar.SCHEMA["properties"])
        if extra:
            # FN-20: verdicts and anything else unexpected are dropped, not logged as data
            log.warning("twin-guard dropped sidecar keys: %s", ", ".join(extra)[:200])
        out = {}
        if side.get("stage") in sidecar.STAGES:
            out["stage"] = side["stage"]
        if isinstance(side.get("summary"), str):
            out["summary"] = sanitizer.sanitize(side["summary"])[:SUMMARY_MAX]
        return out

    def _decide(self, tool_name, args, session_id, side):
        """The rules and the gate: (Decision, Hermes directive or None)."""
        B = gate.Decision.BLOCK
        if not isinstance(args, dict):
            return B, block(f"{tool_name}: arguments are not an object")
        if ERROR_MARKER in args:
            return B, block(f"{tool_name}: argument check failed")
        if sidecar.KEY in args:
            return B, block(f"{tool_name}: sidecar was not removed")
        meta = self.config["tools"].get(tool_name)
        seen = self.seen_for(session_id)
        violations, shown, unlisted, origins = [], [], [], []
        for ok, url in _addresses(meta, args):
            shown.append(url)
            if not ok or not addresses.is_allowed(seen, url):
                violations.append(f"address not seen: {url}")
                continue
            origins.append(addresses.origin_of(seen, url))
            if (origins[-1] == "link"
                    and addresses.host_of(url) not in self.config["link_hosts"]):
                unlisted.append(url)    # decision K1: a page chose it, host not trusted
        confidence = side.get("confidence") if side else None
        if origins and all(o == "principal" for o in origins):
            confidence = "sure"         # decision C1: the person typed every address
        decision = gate.resolve(
            violations, gate.decide(dict(meta) if meta else None, confidence,
                                    self.config["budget"]))
        if decision is gate.Decision.ALLOW and unlisted:
            decision = gate.Decision.ESCALATE
        if decision is gate.Decision.BLOCK:
            msg = f"{tool_name}: " + "; ".join(violations)
            if any(v.startswith("address not seen") for v in violations):
                msg += NOT_SEEN_HINT
            return decision, block(msg)
        if decision is gate.Decision.ALLOW:
            return decision, None
        text = self._approval_text(tool_name, meta, side, shown, unlisted)
        if not self._shown_in_full(text):
            return B, block(f"{tool_name}: the approval request would not be shown in full "
                            "(Hermes's secret redaction shortens it), so it was not asked")
        return decision, {"action": "approve", "message": text}

    def _shown_in_full(self, text):
        """US-01: Hermes 0.19.0 passes approval text through
        agent.redact.redact_sensitive_text before showing it (tools/approval.py),
        which can shorten an address. If it would change, or can't be checked,
        the request is not asked."""
        redact = self.redact
        if redact is None:
            try:
                from agent.redact import redact_sensitive_text as redact
            except Exception:  # noqa: BLE001 (not running inside Hermes)
                return False
        try:
            return redact(text) == text
        except Exception:  # noqa: BLE001
            return False

    def _approval_text(self, tool_name, meta, side, shown, unlisted=()):
        why = ("tool metadata unknown" if meta is None
               else "not low risk: needs to be reversible, free and reach no one"
               if not gate.is_low_risk(dict(meta), self.config["budget"])
               else "model is not sure" if not gate.is_sure(
                   side.get("confidence") if side else None)
               else "a fetched page linked to a host not in link_hosts")
        parts = [f"twin-guard: approval needed for {tool_name} ({why})."]
        if side and isinstance(side.get("summary"), str):
            summary = sanitizer.sanitize(side["summary"])[:SUMMARY_MAX]
            parts.append(f"Model's summary (untrusted): {summary}")
        for url in shown:
            parts.append(f"Address: {url}")
            if url in unlisted:
                parts.append("  (found on a fetched page; host not in link_hosts)")
        return "\n".join(parts)

    # pre_llm_call: addresses in the principal's own message (origin "principal")
    def pre_llm_call(self, session_id="", user_message=None, model=None, **_):
        if isinstance(model, str) and model:
            self.models[session_id] = model
        for url in addresses.find_in_text(sanitizer.sanitize(user_message or "")
                                          if isinstance(user_message, str) else ""):
            self.remember(session_id, url, "principal")
        return None

    # post_tool_call: search results and page links (origins "search", "link")
    def post_tool_call(self, tool_name="", result=None, session_id="",
                       status="", tool_call_id="", **_):
        row = self.open_rows.pop(tool_call_id, None) if tool_call_id else None
        if row is not None:
            decision_log.close_row(self.conn, trace_id=row[0], span_id=row[1],
                                   status=status, end_time=decision_log.now_ns())
        meta = self.config["tools"].get(tool_name)
        seeds = meta.get("seeds") if meta else None
        if seeds is None or status != "ok" or not isinstance(result, str):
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

    # transform_llm_output: the final reply, through the output filter (SEC-03)
    def transform_llm_output(self, response_text="", **_):
        out = output_filter.filter_output(response_text, self.config["output_hosts"])
        return out or REPLY_WITHHELD    # Hermes keeps the raw reply on an empty string

    def transform_tool_result(self, tool_name="", result=None, **_):
        if not isinstance(result, str):
            result = "" if result is None else str(result)
        return label.label(sanitizer.sanitize(sanitizer.decode_json_escapes(result)),
                           f"tool:{tool_name}")


NOT_SEEN_HINT = (". Only addresses the person wrote in full, search results and links "
                 "on pages already fetched can be opened. Don't guess other addresses; "
                 "ask the person for the exact address.")


def verdict_command(conn):
    """/verdict SPAN_ID right|wrong (decision L2, opt-in)."""
    def handler(raw_args=""):
        parts = (raw_args or "").split()
        if len(parts) != 2 or parts[1] not in decision_log.VERDICTS:
            return "usage: /verdict SPAN_ID right|wrong"
        try:
            n = decision_log.record_verdict(conn, parts[0], parts[1])
        except Exception as exc:  # noqa: BLE001
            log.error("twin-guard /verdict failed: %r", exc)
            return "verdict not recorded (error logged)"
        return "verdict recorded" if n else f"no decision with span {parts[0]}"
    return handler


def config_error_block(message):
    """pre_tool_call used when configuration failed: block every call."""
    def pre_tool_call(tool_name="", **_):
        return block(f"configuration error, all tools blocked: {message}")
    return pre_tool_call


def config_error_execution(message):
    """llm_execution used when configuration failed: nothing real goes out (SEC-13)."""
    def llm_execution(request=None, next_call=None, **_):
        return next_call(redactor.stub_request(request))
    return llm_execution


def config_error_reply(message):
    """transform_llm_output used when configuration failed: no unfiltered reply."""
    def transform_llm_output(**_):
        return f"[twin-guard: reply withheld, configuration error: {message}]"
    return transform_llm_output


def wire(ctx, guard):
    """Register the guarded callbacks on a Hermes plugin context."""
    ctx.register_middleware("llm_request", guarded(lambda e: None)(guard.llm_request))
    ctx.register_middleware("llm_execution", guard.llm_execution)   # fails closed itself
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
    ctx.register_hook(
        "transform_llm_output",
        guarded(lambda e: REPLY_WITHHELD)(guard.transform_llm_output))
