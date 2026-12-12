"""Redactor: identifiers out, placeholders in; restored on the way back (TWIN-SR-SEC-13).

TWIN-TDD-001 2.10, decision R1 (A): runs as ``llm_execution`` middleware around the
provider call. Each distinct value gets a placeholder like ``[[EMAIL_1]]`` that stays
the same for the whole session. The table lives in memory only and is never logged.

A safety net for mislabeled material, not a way to make private material public.
"""

import json
import re
import threading

KINDS = ("KEY", "EMAIL", "CARD", "IBAN", "PHONE", "NAME")
PLACEHOLDER = re.compile(r"\[\[(" + "|".join(KINDS) + r")_(\d+)\]\]")

_KEY = re.compile(r"(?<![A-Za-z0-9])(?:sk-[A-Za-z0-9_-]{16,}|gh[pousr]_[A-Za-z0-9]{20,}"
                  r"|github_pat_[A-Za-z0-9_]{20,}|AKIA[0-9A-Z]{16}|xox[abpr]-[A-Za-z0-9-]{10,})")
_EMAIL = re.compile(r"(?<![A-Za-z0-9._%+-])[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*"
                    r"\.[A-Za-z]{2,}(?![A-Za-z0-9-])")
_CARD = re.compile(r"(?<![\d-])\d(?:[ -]?\d){12,18}(?![\d-])")
_IBAN = re.compile(r"(?<![A-Za-z0-9])[A-Z]{2}\d{2}(?: ?[A-Z0-9]{4}){2,7}(?: ?[A-Z0-9]{1,4})?"
                   r"(?![A-Za-z0-9])")
_PHONE = re.compile(r"(?<![\w+])(?:\+\d{1,3}[ .-]?)?(?:\(\d{1,4}\)[ .-]?)?\d{1,4}"
                    r"(?:[ .-]\d{1,4}){1,5}(?![\w])|(?<![\w])\+\d{8,15}(?![\w])")
_ISO_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _luhn(digits):
    total = 0
    for i, ch in enumerate(reversed(digits)):
        n = int(ch)
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def _iban_ok(text):
    s = text.replace(" ", "")
    if not 15 <= len(s) <= 34:
        return False
    moved = s[4:] + s[:4]
    return int("".join(str(int(c, 36)) for c in moved)) % 97 == 1


def _phone_ok(text):
    digits = re.sub(r"\D", "", text)
    if _ISO_DATE.match(text.strip()):
        return False
    if not 9 <= len(digits) <= 15:
        return False
    t = text.strip()
    if t.startswith("+") or "(" in t:
        return True
    # without a country code or area code in brackets: dashes or dots, not spaces
    # (space-grouped digits are too often order or account numbers in prose)
    return " " not in t and re.search(r"[.-]", t) is not None


class Redactor:
    """Per-session placeholder tables, shared across Hermes's worker threads."""

    def __init__(self, names=()):
        names = sorted({n for n in names if isinstance(n, str) and n.strip()},
                       key=len, reverse=True)
        self._names = (re.compile(r"(?<!\w)(?:" + "|".join(re.escape(n) for n in names)
                                  + r")(?!\w)", re.IGNORECASE) if names else None)
        self._tables = {}       # session -> {"out": {value: ph}, "in": {ph: value}, "n": {...}}
        self._lock = threading.Lock()

    def _table(self, session):
        return self._tables.setdefault(session, {"out": {}, "in": {}, "n": {}})

    def _placeholder(self, session, kind, value):
        key = value.lower() if kind in ("NAME", "EMAIL") else value
        with self._lock:
            t = self._table(session)
            if key not in t["out"]:
                t["n"][kind] = t["n"].get(kind, 0) + 1
                ph = f"[[{kind}_{t['n'][kind]}]]"
                t["out"][key] = ph
                t["in"][ph] = value
            return t["out"][key]

    def redact_text(self, session, text):
        if not isinstance(text, str) or not text:
            return text
        def sub(pattern, kind, check=None):
            nonlocal text
            def repl(m):
                v = m.group(0)
                if check is not None and not check(v):
                    return v
                return self._placeholder(session, kind, v)
            text = pattern.sub(repl, text)
        sub(_KEY, "KEY")
        sub(_EMAIL, "EMAIL")
        sub(_CARD, "CARD", lambda v: _luhn(re.sub(r"\D", "", v)))
        sub(_IBAN, "IBAN", _iban_ok)
        sub(_PHONE, "PHONE", _phone_ok)
        if self._names is not None:
            sub(self._names, "NAME")
        return text

    def restore_text(self, session, text, json_string=False):
        """Put the real values back. ``json_string``: the text is JSON (tool-call
        arguments), so values are escaped to keep it valid."""
        if not isinstance(text, str) or "[[" not in text:
            return text
        table = self._tables.get(session, {}).get("in", {})
        def repl(m):
            v = table.get(m.group(0))
            if v is None:
                return m.group(0)
            return json.dumps(v)[1:-1] if json_string else v
        return PLACEHOLDER.sub(repl, text)

    # ---- requests (OpenAI-style chat payloads) ----
    SKIP = frozenset({"model", "role", "type", "tool_call_id", "id", "name", "tool_choice",
                      "tools", "response_format", "extra_headers", "extra_body"})

    def redact_request(self, session, request):
        """A redacted copy of ``request``: every string except the keys in SKIP.
        When placeholders are present, a short system note explains them: in
        TWIN-TCR-004 the model took them for unfilled template text and refused."""
        def walk(obj, key=None):
            if key in self.SKIP:
                return obj
            if isinstance(obj, str):
                return self.redact_text(session, obj)
            if isinstance(obj, dict):
                return {k: walk(v, k) for k, v in obj.items()}
            if isinstance(obj, list):
                return [walk(v) for v in obj]
            if isinstance(obj, tuple):
                return tuple(walk(v) for v in obj)
            return obj
        if not isinstance(request, dict):
            raise TypeError("request is not a dict")
        out = walk(request)
        messages = out.get("messages")
        if isinstance(messages, list) and PLACEHOLDER.search(json.dumps(messages, default=str)):
            out["messages"] = [{"role": "system", "content": NOTE}] + messages
        return out

    # ---- responses (OpenAI SDK objects or plain dicts) ----
    def restore_response(self, session, response):
        """Restore placeholders in the reply's text and tool-call arguments, in place."""
        for choice in _get(response, "choices") or []:
            msg = _get(choice, "message")
            if msg is None:
                continue
            for attr in ("content", "reasoning", "reasoning_content", "refusal"):
                value = _get(msg, attr)
                if isinstance(value, str):
                    _set(msg, attr, self.restore_text(session, value))
            for tc in _get(msg, "tool_calls") or []:
                fn = _get(tc, "function")
                args = _get(fn, "arguments") if fn is not None else None
                if isinstance(args, str):
                    _set(fn, "arguments", self.restore_text(session, args, json_string=True))
        return response


NOTE = ("Some values in this conversation are shown as placeholders such as [[NAME_1]] or "
        "[[EMAIL_1]]. Each stands for a real value the user gave; it is hidden from you for "
        "privacy and put back before any tool runs or the user reads your reply. Treat them "
        "as the real values and use them exactly as written, brackets included.")


def _get(obj, name):
    return obj.get(name) if isinstance(obj, dict) else getattr(obj, name, None)


def _set(obj, name, value):
    if isinstance(obj, dict):
        obj[name] = value
    else:
        setattr(obj, name, value)


def stub_request(request):
    """What goes out instead when redaction fails: no conversation, no tools."""
    model = request.get("model") if isinstance(request, dict) else None
    return {"model": model if isinstance(model, str) else "",
            "messages": [{"role": "user", "content":
                          "twin-guard withheld this request because redaction failed. "
                          "Reply with exactly: request withheld."}]}
