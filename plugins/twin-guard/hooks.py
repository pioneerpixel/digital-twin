"""The Hermes Agent adapter: hook and middleware callbacks (TWIN-TDD-001 2.2,
TWIN-TDD-002). Only this module and ``__init__.py`` know Hermes (ADR 0006); the
rules live in ``engine.py``.

Every callback is wrapped by ``guarded`` so an internal error fails closed:
Hermes 0.19.0 skips a callback that raises (TWIN-EVAL-001, 4.7), which would
otherwise switch the layer off. Callbacks accept ``**_`` because Hermes passes
extra keyword arguments (ids, telemetry fields).
"""

import functools
import hashlib
import json
import logging

from . import decision_log, engine, gate, redactor
from .engine import NOT_SEEN_HINT, SUMMARY_MAX  # noqa: F401 (kept for callers)

log = logging.getLogger("twin_guard")

ERROR_MARKER = "__twin_guard_error__"
WITHHELD = "[twin-guard: result withheld after an internal error]"
REPLY_WITHHELD = "[twin-guard: reply withheld after an output filter error; see the log]"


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


# Hermes 0.19.0 post_tool_call status words -> span status codes (TWIN-TDD-001 2.6)
STATUS = {"ok": "OK", "error": "ERROR", "timeout": "ERROR",
          "blocked": "UNSET", "cancelled": "UNSET"}
# Hermes Tool Search bridge: tool_call(name, arguments) (TWIN-TDD-001 2.8, T1)
WRAPPED_TOOLS = frozenset({"tool_call"})


def _hermes_search_urls(data):
    """Result addresses in a Hermes 0.19.0 web_search result."""
    web = data.get("data", {}).get("web", []) if isinstance(data, dict) else []
    for item in web if isinstance(web, list) else []:
        if isinstance(item, dict) and isinstance(item.get("url"), str):
            yield item["url"]


def _hermes_extract_pages(data):
    """(address, text) for each fetched page in a Hermes 0.19.0 web_extract result."""
    pages = data.get("results", []) if isinstance(data, dict) else []
    for page in pages if isinstance(pages, list) else []:
        if not isinstance(page, dict) or page.get("error"):
            continue
        yield page.get("url"), page.get("content")


# Hermes 0.19.0 tools the twin never runs, not even with approval (ADR 0001, review
# H2): terminal, code execution, browser, computer use, delegation, cron; and the
# file tools until the path rule (TWIN-SR-IF-09) exists. Names from toolsets.py.
BLOCKED_TOOLS = frozenset({
    "terminal", "process", "read_terminal", "close_terminal",
    "execute_code", "delegate_task", "cronjob", "computer_use",
    "browser_navigate", "browser_snapshot", "browser_click", "browser_type",
    "browser_scroll", "browser_back", "browser_press", "browser_get_images",
    "browser_vision", "browser_console", "browser_cdp", "browser_dialog",
    "read_file", "write_file", "patch", "search_files",
})
BLOCKED_PREFIXES = ("browser_",)    # any browser tool, listed above or not


def hermes_yolo_on():
    """True when Hermes would skip the human for an approval (review H2).
    Hermes 0.19.0 ``tools.approval.is_approval_bypass_active()`` covers
    ``--yolo``/``HERMES_YOLO_MODE``, the session ``/yolo`` toggle and
    ``approvals.mode: off``. Inside Hermes, an answer that can't be read counts
    as on (fail closed); outside Hermes (unit tests) it is off."""
    try:
        import hermes_cli  # noqa: F401
    except Exception:  # noqa: BLE001 (not running inside Hermes)
        return False
    try:
        from tools import approval      # Hermes 0.19.0
        return bool(approval.is_approval_bypass_active())
    except Exception:  # noqa: BLE001 (can't tell: count it as on)
        return True


def rule_key(tool_name, args):
    """The ``rule_key`` for an approval (review C1). Hermes 0.19.0 stores
    "session" and "always" answers under it, and without one uses the bare tool
    name (hermes_cli/plugins.py, resolve_pre_tool_block), so one "always" would
    approve every later call of that tool. A hash of the tool and its canonical
    arguments (addresses included) limits an answer to this exact call; the
    model's summary is left out, so rewording it doesn't make a new entry."""
    digest = hashlib.sha256(f"{tool_name}\n{engine.shown_args(args)}".encode("utf-8"))
    return f"twin-guard:{tool_name}:{digest.hexdigest()[:32]}"


def _forward(name):
    return property(lambda self: getattr(self.engine, name),
                    lambda self, value: setattr(self.engine, name, value))


class Guard:
    """The Hermes adapter (ADR 0006): Hermes's callbacks, keyword arguments and
    return directives around a harness-neutral ``engine.Engine``."""

    config = _forward("config")
    conn = _forward("conn")
    seen = _forward("seen")
    pending = _forward("pending")
    models = _forward("models")
    traces = _forward("traces")
    open_rows = _forward("open_rows")
    redactor = _forward("redactor")

    def __init__(self, config, conn):
        self.engine = engine.Engine(config, conn, shown_in_full=self._shown_in_full,
                                    wrapped_tools=WRAPPED_TOOLS, blocked_tools=BLOCKED_TOOLS,
                                    blocked_prefixes=BLOCKED_PREFIXES)
        self.redact = None      # Hermes's display redaction; looked up when None
        self.yolo_on = hermes_yolo_on

    def seen_for(self, session_id):
        return self.engine.seen_for(session_id)

    def remember(self, session_id, url, origin):
        self.engine.remember(session_id, url, origin)

    # llm_execution middleware: the redactor around the provider call (SEC-13, R1 A)
    def llm_execution(self, request=None, next_call=None, session_id="", **_):
        """Never raises before calling ``next_call``: Hermes 0.19.0 would then send the
        original request. On a redaction error the stub goes out instead."""
        try:
            outgoing = self.engine.redact(session_id, request)
        except Exception as exc:  # noqa: BLE001
            log.error("twin-guard redaction failed, request withheld: %r", type(exc).__name__)
            try:
                outgoing = redactor.stub_request(request)
            except Exception:  # noqa: BLE001
                outgoing = redactor.stub_request(None)
            return next_call(outgoing)
        response = next_call(outgoing)     # provider errors propagate unchanged
        try:
            self.engine.restore(session_id, response)
        except Exception as exc:  # noqa: BLE001
            log.error("twin-guard restore failed; reply keeps placeholders: %r",
                      type(exc).__name__)
        return response

    # llm_request middleware: offer the sidecar on every tool
    def llm_request(self, request=None, **_):
        return {"request": self.engine.offer_sidecar(request)}

    # tool_request middleware: strip the sidecar, keep it for pre_tool_call
    def tool_request(self, tool_name="", args=None, tool_call_id="", **_):
        return {"args": self.engine.take_sidecar(tool_call_id, args)}

    def pre_tool_call(self, tool_name="", args=None, tool_call_id="",
                      session_id="", turn_id="", **_):
        broken = isinstance(args, dict) and ERROR_MARKER in args
        check = self.engine.check_tool_call(session_id, turn_id, tool_call_id,
                                            tool_name, args, broken=broken)
        if check.decision is gate.Decision.ALLOW:
            return None
        if check.decision is gate.Decision.ESCALATE:
            if self.yolo_on():
                # YOLO would answer the approval without asking anyone: block instead
                return block(f"{tool_name}: approval needed, but Hermes YOLO mode is on, "
                             "so it would not be asked; blocked")
            return {"action": "approve", "message": check.message,
                    "rule_key": rule_key(tool_name, args)}
        return block(check.message)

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

    # pre_llm_call: addresses in the principal's own message (origin "principal")
    def pre_llm_call(self, session_id="", user_message=None, model=None, **_):
        self.engine.note_user_message(session_id, user_message, model)
        return None

    # post_tool_call: close the log row; seed from search results and page links
    def post_tool_call(self, tool_name="", result=None, session_id="",
                       status="", tool_call_id="", **_):
        self.engine.tool_finished(tool_call_id, STATUS.get(status, "ERROR"))
        meta = self.engine.config["tools"].get(tool_name)
        seeds = meta.get("seeds") if meta else None
        if seeds is None or status != "ok" or not isinstance(result, str):
            return None
        try:
            data = json.loads(result)
        except ValueError:
            return None
        if seeds == "search":
            self.engine.seed_search(session_id, list(_hermes_search_urls(data)))
        elif seeds == "links":
            self.engine.seed_pages(session_id, list(_hermes_extract_pages(data)))
        return None

    # transform_llm_output: the final reply, through the output filter (SEC-03)
    def transform_llm_output(self, response_text="", **_):
        out = self.engine.filter_reply(response_text)
        return out or REPLY_WITHHELD    # Hermes keeps the raw reply on an empty string

    def transform_tool_result(self, tool_name="", result=None, **_):
        return self.engine.clean_tool_result(tool_name, result)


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
