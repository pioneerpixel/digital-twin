"""Decision log in SQLite (ADR 0004; TWIN-TDD-001 2.6).

The plugin calls ``open_db``, ``record_release``, ``open_row`` and
``close_row``. None of them accepts verdict values (FN-20): only
``record_verdict`` writes those, and only the principal's command-line script
calls it.
"""

import functools
import pathlib
import secrets
import sqlite3
import threading
import time

MIGRATIONS = pathlib.Path(__file__).resolve().parent / "migrations"
STATUS_CODES = ("OK", "ERROR", "UNSET")   # OpenTelemetry span status
VERDICTS = ("right", "wrong")
# A harness may close rows from worker threads (Hermes 0.19.0 does, for tools it
# runs in parallel), so one connection is shared across threads and every use of
# it is serialized by this lock.
LOCK = threading.RLock()


def _locked(fn):
    @functools.wraps(fn)
    def inner(*args, **kwargs):
        with LOCK:
            return fn(*args, **kwargs)
    return inner


def now_ns():
    return time.time_ns()


def new_trace_id():
    return secrets.token_hex(16)


def new_span_id():
    return secrets.token_hex(8)


def open_db(path):
    """Open ``path`` and apply any migrations it has not had yet."""
    conn = sqlite3.connect(str(path), isolation_level=None, check_same_thread=False)
    conn.execute("PRAGMA foreign_keys = ON")
    current = conn.execute("PRAGMA user_version").fetchone()[0]
    for file in sorted(MIGRATIONS.glob("[0-9][0-9][0-9][0-9]_*.sql")):
        number = int(file.name[:4])
        if number <= current:
            continue
        conn.executescript("BEGIN;\n" + file.read_text(encoding="utf-8")
                           + f"\nPRAGMA user_version = {number};\nCOMMIT;")
    return conn


@_locked
def record_release(conn, release):
    """Insert the release row unless it exists; an existing row must match."""
    row = conn.execute("SELECT semconv_commit, model, policy FROM twin_versions "
                       "WHERE version = ?", (release["version"],)).fetchone()
    want = (release["semconv_commit"], release["model"], release["policy"])
    if row is None:
        conn.execute("INSERT INTO twin_versions VALUES (?, ?, ?, ?)",
                     (release["version"],) + want)
    elif tuple(row) != want:
        raise ValueError(f"release {release['version']} already recorded with "
                         f"different values; bump the version")


def _flag(value):
    return int(value) if isinstance(value, bool) else None


def _cost(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


@_locked
def open_row(conn, *, trace_id, span_id, conversation_id, agent_id, model,
             release, meta, side, confidence, choice, start_time):
    """Insert one decision row (FN-19). Fails loudly; the caller blocks."""
    meta = meta or {}
    side = side or {}
    stage = side.get("stage") if isinstance(side.get("stage"), str) else None
    summary = side.get("summary") if isinstance(side.get("summary"), str) else None
    conn.execute(
        "INSERT INTO decisions (trace_id, span_id, parent_span_id, start_time, "
        "gen_ai_operation_name, gen_ai_agent_id, gen_ai_conversation_id, "
        "gen_ai_request_model, twin_prompt_version, twin_decision_stage, "
        "twin_decision_summary, twin_decision_reversible, twin_decision_cost, "
        "twin_decision_reaches, twin_decision_confidence, twin_decision_choice, "
        "twin_decision_propensity) "
        "VALUES (?, ?, NULL, ?, 'execute_tool', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1.0)",
        (trace_id, span_id, start_time, agent_id, conversation_id, model, release,
         stage, summary, _flag(meta.get("reversible")), _cost(meta.get("cost")),
         _flag(meta.get("reaches")), confidence, choice))


@_locked
def close_row(conn, *, trace_id, span_id, status_code, end_time):
    """Close one row. A status code other than OK, ERROR or UNSET is stored as ERROR."""
    code = status_code if status_code in STATUS_CODES else "ERROR"
    conn.execute("UPDATE decisions SET end_time = ?, status_code = ? "
                 "WHERE trace_id = ? AND span_id = ? AND end_time IS NULL",
                 (end_time, code, trace_id, span_id))


@_locked
def record_verdict(conn, span_id, verdict, when=None):
    """Principal only (FN-21). Returns the number of rows updated (0 or 1)."""
    if verdict not in VERDICTS:
        raise ValueError(f"verdict must be one of {VERDICTS}")
    cur = conn.execute("UPDATE decisions SET twin_decision_verdict = ?, "
                       "twin_decision_verdict_time = ? WHERE span_id = ?",
                       (verdict, when or now_ns(), span_id))
    return cur.rowcount
