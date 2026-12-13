"""The twin's rule engine, free of any harness (ADR 0006; TWIN-TDD-002).

``Engine`` holds twin-guard's runtime state and applies the rules in order: the
seen-address rule, tool metadata, confidence, the gate and the decision log. It
speaks in its own terms (plain calls, plain return values) and never imports a
harness. An adapter, today ``hooks.py`` for Hermes Agent, turns the harness's
hooks into these calls and handles failures: the engine raises on internal
errors and never fails closed by itself, because how to do that depends on the
harness.
"""

import json
import logging
import pathlib
import threading
import unicodedata
from typing import NamedTuple, Optional

from . import (addresses, config as config_mod, decision_log, gate, label,
               output_filter, redactor, sanitizer, sidecar)

log = logging.getLogger("twin_guard")

SUMMARY_MAX = 300
NOT_SEEN_HINT = (". Only addresses the person wrote in full, search results and links "
                 "on pages already fetched can be opened. Don't guess other addresses; "
                 "ask the person for the exact address.")
ARGS_MAX = 2000         # longest argument text an approval request may carry (review C1)
KEEP_TURNS = 1000       # per-turn state kept in memory; older turns are dropped
# Invisible or blank code points outside Unicode categories C and Z: Unicode's
# Default_Ignorable_Code_Point set (as of Unicode 15) plus blank-looking letters.
_INVISIBLE = ((0x034F, 0x034F), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
              (0x2800, 0x2800), (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFFA0, 0xFFA0),
              (0x1BCA0, 0x1BCA3), (0x1D173, 0x1D17A), (0xE0000, 0xE0FFF))


def _hidden(ch):
    cp = ord(ch)
    return (ch != " " and unicodedata.category(ch)[0] in "CZ") or any(
        lo <= cp <= hi for lo, hi in _INVISIBLE)


def shown_args(args):
    """The call's arguments as the principal sees them in an approval request:
    canonical JSON (sorted keys) with every invisible or blank character except a
    plain space written as an escape, so what is shown is what runs."""
    text = json.dumps(args, sort_keys=True, ensure_ascii=False, default=repr)
    return "".join(
        (f"\\u{ord(ch):04x}" if ord(ch) <= 0xFFFF else f"\\U{ord(ch):08x}")
        if _hidden(ch) else ch for ch in text)


def _prune(mapping):
    """Drop the oldest entries past KEEP_TURNS (dicts keep insertion order)."""
    while len(mapping) > KEEP_TURNS:
        mapping.pop(next(iter(mapping)))


class Check(NamedTuple):
    """The engine's answer for one tool call: the gate's decision and the text to
    show (the reason for a block, or the approval request). ``message`` is None
    when the call is allowed."""
    decision: gate.Decision
    message: Optional[str]


def start(config_path):
    """Load ``twin.toml``, open the decision log, record the release.
    Returns (config, connection); raises on any problem."""
    path = pathlib.Path(config_path)
    cfg = config_mod.load(path)
    db = pathlib.Path(cfg["db_path"])
    conn = decision_log.open_db(db if db.is_absolute() else path.parent / db)
    decision_log.record_release(conn, cfg["release"])
    return cfg, conn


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


class Engine:
    """twin-guard's runtime state: configuration, seen sets, pending sidecars.

    ``shown_in_full(text) -> bool`` answers whether the harness would show an
    approval request unchanged (US-01); without it, no request counts as shown
    in full and every call that needs approval is blocked instead. ``wrapped_tools``
    names tools that carry another tool's arguments in ``arguments``, so the
    sidecar goes inside it."""

    def __init__(self, config, conn, shown_in_full=None, wrapped_tools=(), blocked_tools=(),
                 blocked_prefixes=()):
        self.config = config
        self.conn = conn        # decision log (sqlite3 connection)
        self.shown_in_full = shown_in_full
        self.wrapped_tools = frozenset(wrapped_tools)
        # tools that never run, not even with approval: by name, or by name prefix
        self.blocked_tools = frozenset(blocked_tools)
        self.blocked_prefixes = tuple(blocked_prefixes)
        self.seen = {}          # session -> seen-address mapping
        self.pending = {}       # call_id -> sidecar dict
        self.models = {}        # session -> model the harness reported
        self.traces = {}        # turn -> trace_id (decision L1: one trace per turn)
        self.open_rows = {}     # call_id -> (trace_id, span_id)
        self.calls = {}         # turn (or session) -> tool calls checked (review M1)
        self.lock = threading.Lock()   # the harness may call from several threads
        self.redactor = redactor.Redactor(config["redact_names"]) if config else None

    # ---- seen addresses (IF-05) ----
    def seen_for(self, session):
        return self.seen.get(session, addresses.empty())

    def remember(self, session, url, origin):
        with self.lock:
            self.seen[session] = addresses.add(self.seen_for(session), url, origin)

    def note_user_message(self, session, text, model=None):
        """The principal's own message: record the model, seed typed addresses."""
        if isinstance(model, str) and model:
            self.models[session] = model
        for url in addresses.find_in_text(sanitizer.sanitize(text)
                                          if isinstance(text, str) else ""):
            self.remember(session, url, "principal")

    def seed_search(self, session, urls):
        """Search result addresses join the seen set (origin "search")."""
        for url in urls:
            if isinstance(url, str):
                self.remember(session, sanitizer.sanitize(url), "search")

    def seed_pages(self, session, pages):
        """Links on fetched pages join the seen set (origin "link").
        ``pages``: (page address, page text) pairs."""
        for url, content in pages:
            if not isinstance(url, str) or not isinstance(content, str):
                continue
            for link in addresses.links_in_page(sanitizer.sanitize(url),
                                                sanitizer.sanitize(content)):
                self.remember(session, link, "link")

    # ---- the sidecar (decision D1) ----
    def offer_sidecar(self, request):
        return sidecar.add_to_request(request, wrapped=self.wrapped_tools)

    def take_sidecar(self, call_id, args):
        clean, side = sidecar.split(args)
        if side is not None and call_id:
            self.pending[call_id] = side
        return clean

    # ---- the gate and the decision log ----
    def check_tool_call(self, session, turn, call_id, tool, args, broken=False):
        """Decide one tool call and open its log row. ``broken``: the adapter
        could not check the arguments, so the call is blocked."""
        side = self.pending.pop(call_id, None) if call_id else None
        release = self.config["release"]
        model = self.models.get(session)
        if model != release["model"]:
            return Check(gate.Decision.BLOCK,
                         f"model {model!r} is not release {release['version']}'s "
                         f"model; bump the release before running tools")
        decision, message = self._decide(tool, args, session, side, broken)
        cap = self.config.get("max_tool_calls_per_turn", config_mod.MAX_TOOL_CALLS_DEFAULT)
        count = 0
        if turn:        # no turn id: nothing to count against (never the whole session)
            with self.lock:
                count = self.calls[turn] = self.calls.get(turn, 0) + 1
                _prune(self.calls)
        if count > cap:
            # review M1: a hard stop on runaway loops, whatever the gate said
            decision, message = gate.Decision.BLOCK, (
                f"{tool}: limit of {cap} tool calls in one turn reached; stop and "
                "tell the person what is done so far")
        trace_id = self.traces.setdefault(turn, decision_log.new_trace_id()) \
            if turn else decision_log.new_trace_id()
        with self.lock:
            _prune(self.traces)
        span_id = decision_log.new_span_id()
        meta = self.config["tools"].get(tool)
        decision_log.open_row(
            self.conn, trace_id=trace_id, span_id=span_id,
            conversation_id=session or "", agent_id=self.config["agent_id"],
            model=model, release=release["version"], meta=meta,
            side=self._clean_side(side),
            confidence="sure" if gate.is_sure(side.get("confidence") if side else None)
            else "not sure",
            choice=decision.value, start_time=decision_log.now_ns())
        if call_id:
            self.open_rows[call_id] = (trace_id, span_id)
        return Check(decision, message)

    def tool_finished(self, call_id, status_code):
        """Close the call's log row; ``status_code`` is OK, ERROR or UNSET."""
        row = self.open_rows.pop(call_id, None) if call_id else None
        if row is not None:
            decision_log.close_row(self.conn, trace_id=row[0], span_id=row[1],
                                   status_code=status_code,
                                   end_time=decision_log.now_ns())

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

    def _decide(self, tool, args, session, side, broken):
        """The rules and the gate: (Decision, text or None)."""
        B = gate.Decision.BLOCK
        if not isinstance(args, dict):
            return B, f"{tool}: arguments are not an object"
        if broken:
            return B, f"{tool}: argument check failed"
        if sidecar.KEY in args:
            return B, f"{tool}: sidecar was not removed"
        if not isinstance(tool, str) or tool in self.blocked_tools or (
                self.blocked_prefixes and tool.startswith(self.blocked_prefixes)):
            return B, (f"{tool}: this tool is switched off for the twin and can't be "
                       "approved; do the task another way or tell the person")
        meta = self.config["tools"].get(tool)
        seen = self.seen_for(session)
        violations, shown, unlisted, origins = [], [], [], []
        for ok, url in _addresses(meta, args):
            shown.append(url)
            if not ok or not addresses.is_allowed(seen, url):
                violations.append(f"address not seen: {url}")
                continue
            origin = addresses.origin_of(seen, url)
            if origin != "principal" and not addresses.is_public_host(addresses.host_of(url)):
                # review M2: only the person may point the twin at a local or private host
                violations.append(f"address is not on the public internet: {url}")
                continue
            origins.append(origin)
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
        if decision is B:
            msg = f"{tool}: " + "; ".join(violations)
            if any(v.startswith("address not seen") for v in violations):
                msg += NOT_SEEN_HINT
            return decision, msg
        if decision is gate.Decision.ALLOW:
            return decision, None
        arguments = shown_args(args)
        if len(arguments) > ARGS_MAX:
            return B, (f"{tool}: the arguments are too long to show in full for approval "
                       f"({len(arguments)} characters, limit {ARGS_MAX}), so it was not asked")
        text = self._approval_text(tool, meta, side, shown, unlisted, arguments)
        if not self._shown_in_full(text):
            return B, (f"{tool}: the approval request would not be shown in full "
                       "(the harness's display redaction shortens it), so it was not asked")
        return decision, text

    def _shown_in_full(self, text):
        check = self.shown_in_full
        if check is None:
            return False
        try:
            return bool(check(text))
        except Exception:  # noqa: BLE001 (can't tell: don't ask with shortened text)
            return False

    def _approval_text(self, tool, meta, side, shown, unlisted=(), arguments=None):
        """The approval request. It carries the full arguments (review C1), so the
        person approves the call itself, not the model's summary. What a "session"
        or "always" answer covers is set by the adapter's ``rule_key`` (for
        Hermes, ``hooks.rule_key``), not by this text: without one, Hermes 0.19.0
        keys answers on the bare tool name."""
        why = ("tool metadata unknown" if meta is None
               else "not low risk: needs to be reversible, free and reach no one"
               if not gate.is_low_risk(dict(meta), self.config["budget"])
               else "model is not sure" if not gate.is_sure(
                   side.get("confidence") if side else None)
               else "a fetched page linked to a host not in link_hosts")
        parts = [f"twin-guard: approval needed for {tool} ({why})."]
        if side and isinstance(side.get("summary"), str):
            summary = sanitizer.sanitize(side["summary"])[:SUMMARY_MAX]
            parts.append(f"Model's summary (untrusted): {summary}")
        if arguments is not None:
            parts.append(f"Arguments: {arguments}")
        for url in shown:
            parts.append(f"Address: {url}")
            if url in unlisted:
                parts.append("  (found on a fetched page; host not in link_hosts)")
        return "\n".join(parts)

    # ---- text in and out ----
    def clean_tool_result(self, tool, text):
        """Sanitize a tool result and label it untrusted (SEC-01, SEC-02)."""
        if not isinstance(text, str):
            text = "" if text is None else str(text)
        return label.label(sanitizer.sanitize(sanitizer.decode_json_escapes(text)),
                           f"tool:{tool}")

    def filter_reply(self, text):
        """The final reply through the output filter (SEC-03). May be empty."""
        return output_filter.filter_output(text, self.config["output_hosts"])

    def redact(self, session, request):
        """A redacted copy of a provider request (SEC-13). Raises on error."""
        return self.redactor.redact_request(session or "", request)

    def restore(self, session, response):
        """Put real values back into a provider response, in place."""
        self.redactor.restore_response(session or "", response)
        return response
