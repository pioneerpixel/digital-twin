#!/usr/bin/env python3
"""Record the principal's verdict on a logged decision (TWIN-SR-FN-21).

Usage: python3 scripts/verdict.py --db PATH SPAN_ID right|wrong
       python3 scripts/verdict.py --db PATH --list [N]

Standard library only. Runs outside Hermes, so the model has no path to it
(FN-20; TWIN-TDD-001 decision L2). Opens an existing twin.db only.
"""

import argparse
import importlib.util
import pathlib
import sqlite3
import sys

PLUGIN = pathlib.Path(__file__).resolve().parent.parent / "plugins" / "twin-guard"


def _decision_log():
    spec = importlib.util.spec_from_file_location("twin_guard_decision_log",
                                                  PLUGIN / "decision_log.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--db", required=True, type=pathlib.Path)
    p.add_argument("--list", nargs="?", const=20, type=int, metavar="N",
                   help="show the N most recent decisions without a verdict")
    p.add_argument("span_id", nargs="?")
    p.add_argument("verdict", nargs="?", choices=["right", "wrong"])
    a = p.parse_args(argv)
    if not a.db.is_file():
        p.error(f"no decision log at {a.db}")
    conn = sqlite3.connect(f"file:{a.db}?mode=rw", uri=True, isolation_level=None)
    if a.list is not None:
        rows = conn.execute(
            "SELECT span_id, datetime(start_time / 1000000000, 'unixepoch'), "
            "twin_decision_choice, twin_decision_confidence, twin_decision_summary "
            "FROM decisions WHERE twin_decision_verdict IS NULL "
            "ORDER BY start_time DESC LIMIT ?", (a.list,)).fetchall()
        for row in rows:
            print("  ".join("" if v is None else str(v) for v in row))
        return 0
    if not (a.span_id and a.verdict):
        p.error("give SPAN_ID and right|wrong, or --list")
    n = _decision_log().record_verdict(conn, a.span_id, a.verdict)
    print("verdict recorded" if n else f"no decision with span {a.span_id}")
    return 0 if n else 1


if __name__ == "__main__":
    sys.exit(main())
