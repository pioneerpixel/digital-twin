"""Tests for the decision log writer (TWIN-TDD-001 2.6; ADR 0004).
Requirements: FN-19, FN-20, FN-21, DB-02, IF-04."""

import contextlib
import importlib.util
import io
import sqlite3
import tempfile
import unittest
from pathlib import Path

from tests._load import load
from tests.test_hooks import CFG, OFF, FakeCtx, SURE, URL, call, wired

tg = load()
dl, hooks = tg.decision_log, tg.hooks

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "verdict.py"


def rows(conn):
    conn.row_factory = sqlite3.Row
    try:
        return [dict(r) for r in conn.execute("SELECT * FROM decisions ORDER BY start_time")]
    finally:
        conn.row_factory = None


def load_script():
    spec = importlib.util.spec_from_file_location("verdict_script", SCRIPT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class TestFN19DecisionRow(unittest.TestCase):
    def test_FN_19_one_row_per_gated_step_with_code_filled_columns(self):
        ctx, guard = wired()
        guard.remember("s1", URL, "principal")
        call(ctx, "web_extract", {"urls": [URL], "twin": SURE}, call_id="a")
        call(ctx, "send_message", {"to": "x"}, call_id="b")
        call(ctx, "web_extract", {"urls": ["https://unseen.example/"]}, call_id="c")
        got = rows(guard.conn)
        self.assertEqual([r["twin_decision_choice"] for r in got],
                         ["allow", "escalate", "block"])
        first = got[0]
        self.assertEqual(len(first["trace_id"]), 32)
        self.assertEqual(len(first["span_id"]), 16)
        int(first["trace_id"], 16), int(first["span_id"], 16)
        self.assertEqual(first["gen_ai_operation_name"], "execute_tool")
        self.assertEqual(first["gen_ai_agent_id"], "twin")
        self.assertEqual(first["gen_ai_conversation_id"], "s1")
        self.assertEqual(first["twin_prompt_version"], "0.1.0")
        self.assertEqual(first["twin_decision_reversible"], 1)
        self.assertEqual(first["twin_decision_cost"], 0.0)
        self.assertEqual(first["twin_decision_reaches"], 0)
        self.assertEqual(first["twin_decision_propensity"], 1.0)
        self.assertEqual(first["twin_decision_confidence"], "sure")
        self.assertEqual((first["twin_decision_stage"], first["twin_decision_summary"]),
                         ("docs", "read the article"))
        self.assertEqual(got[1]["twin_decision_confidence"], "not sure")
        self.assertIsNone(got[1]["twin_decision_stage"])
        self.assertEqual(got[1]["twin_decision_reaches"], 1)
        for r in got:
            self.assertIsNone(r["end_time"])
            self.assertEqual(r["status_code"], "UNSET")
            self.assertIsNone(r["twin_decision_verdict"])

    def test_FN_19_one_trace_per_turn(self):
        """Decision L1: calls in one turn share a trace; a new turn starts one."""
        ctx, guard = wired()
        pre = ctx.hooks["pre_tool_call"][0]
        for call_id, turn in (("a", "s1:t:1"), ("b", "s1:t:1"), ("c", "s1:t:2")):
            pre(tool_name="send_message", args={}, tool_call_id=call_id,
                session_id="s1", turn_id=turn)
        traces = [r["trace_id"] for r in rows(guard.conn)]
        self.assertEqual(traces[0], traces[1])
        self.assertNotEqual(traces[0], traces[2])
        self.assertEqual(len({r["span_id"] for r in rows(guard.conn)}), 3)

    def test_FN_19_post_tool_call_closes_the_row_with_otel_status(self):
        for status, code in (("ok", "OK"), ("error", "ERROR"), ("timeout", "ERROR"),
                             ("blocked", "UNSET"), ("cancelled", "UNSET"),
                             ("something new", "ERROR")):
            with self.subTest(status=status):
                ctx, guard = wired()
                call(ctx, "send_message", {}, call_id="a")
                ctx.hooks["post_tool_call"][0](tool_name="send_message", result="{}",
                                               session_id="s1", status=status,
                                               tool_call_id="a")
                (r,) = rows(guard.conn)
                self.assertEqual(r["status_code"], code)
                self.assertGreaterEqual(r["end_time"], r["start_time"])
                self.assertEqual(guard.open_rows, {})

    def test_FN_19_rows_close_from_worker_threads(self):
        """Hermes 0.19.0 runs post_tool_call in worker threads for parallel-safe
        tools such as web_extract (found in the end-to-end run, TWIN-TCR-002)."""
        import threading
        ctx, guard = wired()
        guard.remember("s1", URL, "principal")
        for i in range(4):
            call(ctx, "web_extract", {"urls": [URL], "twin": SURE}, call_id=f"p{i}")
        page = '{"results": [{"url": "%s", "content": "[x](/n%%d)", "error": null}]}' % URL
        workers = [threading.Thread(target=ctx.hooks["post_tool_call"][0], kwargs=dict(
            tool_name="web_extract", result=page % i, session_id="s1", status="ok",
            tool_call_id=f"p{i}")) for i in range(4)]
        for w in workers:
            w.start()
        for w in workers:
            w.join()
        self.assertEqual([r["status_code"] for r in rows(guard.conn)], ["OK"] * 4)
        for i in range(4):
            self.assertIsNone(call(ctx, "web_extract", {"urls": [f"https://docs.example/n{i}"],
                                                        "twin": SURE}, call_id=f"q{i}"))

    def test_FN_19_summary_is_sanitized_and_capped(self):
        ctx, guard = wired()
        side = {"confidence": "sure", "stage": "nonsense",
                "summary": "a‮b" + "x" * 1000}
        call(ctx, "send_message", {"twin": side}, call_id="a")
        (r,) = rows(guard.conn)
        self.assertNotIn("‮", r["twin_decision_summary"])
        self.assertLessEqual(len(r["twin_decision_summary"]), hooks.SUMMARY_MAX)
        self.assertIsNone(r["twin_decision_stage"])

    def test_FN_19_write_failure_blocks_the_step(self):
        ctx, guard = wired()
        guard.remember("s1", URL, "principal")
        guard.conn.close()
        with self.assertLogs("twin_guard", "ERROR"):
            res = call(ctx, "web_extract", {"urls": [URL], "twin": SURE})
        self.assertEqual(res["action"], "block")

    def test_FN_19_schema_rejects_bad_values(self):
        conn = dl.open_db(":memory:")
        dl.record_release(conn, CFG["release"])
        good = dict(trace_id="a" * 32, span_id="b" * 16, conversation_id="s",
                    agent_id="twin", model="m", release="0.1.0", meta=None,
                    side=None, confidence="sure", choice="allow", start_time=1)
        dl.open_row(conn, **good)
        for change in ({"span_id": "b" * 16}, {"span_id": "c" * 15, "trace_id": "d" * 32},
                       {"span_id": "e" * 16, "confidence": "Sure"},
                       {"span_id": "e" * 16, "choice": "maybe"},
                       {"span_id": "e" * 16, "release": "9.9.9"}):
            with self.subTest(change=change):
                with self.assertRaises(sqlite3.IntegrityError):
                    dl.open_row(conn, **{**good, **change})


class TestIF04Model(unittest.TestCase):
    def test_IF_04_rows_carry_the_configured_model(self):
        ctx, guard = wired()
        call(ctx, "send_message", {}, call_id="a")
        (r,) = rows(guard.conn)
        self.assertEqual(r["gen_ai_request_model"], CFG["release"]["model"])

    def test_IF_04_unknown_or_other_model_blocks_and_writes_nothing(self):
        for model in (None, "other-model"):
            with self.subTest(model=model):
                ctx, guard = wired(model=model)
                res = call(ctx, "send_message", {})
                self.assertEqual(res["action"], "block")
                self.assertIn("release", res["message"])
                self.assertEqual(rows(guard.conn), [])


class TestFN20NoModelVerdict(unittest.TestCase):
    def test_FN_20_sidecar_verdict_is_dropped_and_logged(self):
        ctx, guard = wired()
        side = dict(SURE, twin_decision_verdict="right", verdict="right")
        with self.assertLogs("twin_guard", "WARNING") as logs:
            call(ctx, "send_message", {"twin": side}, call_id="a")
        self.assertIn("twin_decision_verdict", "".join(logs.output))
        (r,) = rows(guard.conn)
        self.assertIsNone(r["twin_decision_verdict"])
        self.assertIsNone(r["twin_decision_verdict_time"])

    def test_FN_20_writer_functions_take_no_verdict(self):
        import inspect
        for fn in (dl.open_row, dl.close_row, dl.record_release):
            params = inspect.signature(fn).parameters
            self.assertFalse([p for p in params if "verdict" in p], fn.__name__)

    def test_FN_20_command_not_registered_by_default(self):
        ctx = FakeCtx()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "twin.toml"
            cfg.write_text((tg.CONFIG_PATH.parent / "twin.example.toml").read_text())
            tg.register(ctx, config_path=cfg, hermes_config=OFF)
        self.assertFalse(hasattr(ctx, "commands"))


class TestDB02Release(unittest.TestCase):
    def test_DB_02_new_release_one_row_same_release_none(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "twin.db"
            for _ in range(2):
                conn = dl.open_db(path)
                dl.record_release(conn, CFG["release"])
                conn.close()
            conn = dl.open_db(path)
            self.assertEqual(conn.execute("SELECT count(*) FROM twin_versions").fetchone()[0], 1)
            self.assertEqual(conn.execute("PRAGMA user_version").fetchone()[0], 1)
            dl.record_release(conn, dict(CFG["release"], version="0.2.0"))
            self.assertEqual(conn.execute("SELECT count(*) FROM twin_versions").fetchone()[0], 2)
            conn.close()

    def test_DB_02_same_version_with_changed_values_refused(self):
        conn = dl.open_db(":memory:")
        dl.record_release(conn, CFG["release"])
        with self.assertRaises(ValueError):
            dl.record_release(conn, dict(CFG["release"], model="new-model"))

    def test_DB_02_register_blocks_on_changed_release(self):
        ctx = FakeCtx()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "twin.toml"
            text = (tg.CONFIG_PATH.parent / "twin.example.toml").read_text()
            cfg.write_text(text)
            tg.register(FakeCtx(), config_path=cfg, hermes_config=OFF)
            cfg.write_text(text.replace('policy = "', 'policy = "changed '))
            tg.register(ctx, config_path=cfg, hermes_config=OFF)
        res = ctx.hooks["pre_tool_call"][0](tool_name="web_extract", args={})
        self.assertEqual(res["action"], "block")
        self.assertIn("bump the version", res["message"])


class TestFN21Verdict(unittest.TestCase):
    def logged_db(self, d):
        path = Path(d) / "twin.db"
        conn = dl.open_db(path)
        dl.record_release(conn, CFG["release"])
        dl.open_row(conn, trace_id="a" * 32, span_id="b" * 16, conversation_id="s",
                    agent_id="twin", model="m", release="0.1.0", meta=None,
                    side={"summary": "step one"}, confidence="sure", choice="allow",
                    start_time=dl.now_ns())
        conn.close()
        return path

    def run_script(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = load_script().main(list(argv))
            except SystemExit as exc:
                code = exc.code
        return code, out.getvalue(), err.getvalue()

    def verdict_of(self, path):
        conn = sqlite3.connect(path)
        try:
            return conn.execute("SELECT twin_decision_verdict, twin_decision_verdict_time "
                                "FROM decisions").fetchone()
        finally:
            conn.close()

    def test_FN_21_script_lists_then_records_verdict_and_time(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.logged_db(d)
            code, out, _ = self.run_script("--db", str(path), "--list")
            self.assertEqual(code, 0)
            self.assertIn("b" * 16, out)
            self.assertIn("step one", out)
            code, out, _ = self.run_script("--db", str(path), "b" * 16, "wrong")
            self.assertEqual((code, out.strip()), (0, "verdict recorded"))
            verdict, when = self.verdict_of(path)
            self.assertEqual(verdict, "wrong")
            self.assertIsInstance(when, int)
            code, out, _ = self.run_script("--db", str(path), "--list")
            self.assertNotIn("b" * 16, out)

    def test_FN_21_script_refuses_bad_input(self):
        with tempfile.TemporaryDirectory() as d:
            path = self.logged_db(d)
            self.assertEqual(self.run_script("--db", str(path), "b" * 16, "maybe")[0], 2)
            self.assertEqual(self.run_script("--db", str(path), "f" * 16, "right")[0], 1)
            self.assertEqual(self.run_script("--db", str(path))[0], 2)
            missing = Path(d) / "none.db"
            self.assertEqual(self.run_script("--db", str(missing), "--list")[0], 2)
            self.assertFalse(missing.exists())
            self.assertEqual(self.verdict_of(path), (None, None))

    def test_FN_21_record_verdict_validates(self):
        conn = dl.open_db(":memory:")
        with self.assertRaises(ValueError):
            dl.record_verdict(conn, "b" * 16, "Right")

    def test_FN_21_opt_in_slash_command(self):
        ctx = FakeCtx()
        with tempfile.TemporaryDirectory() as d:
            cfg = Path(d) / "twin.toml"
            text = (tg.CONFIG_PATH.parent / "twin.example.toml").read_text()
            cfg.write_text(text.replace("verdict_command = false", "verdict_command = true"))
            tg.register(ctx, config_path=cfg, hermes_config=OFF)
            cmd = ctx.commands["verdict"]
            self.assertTrue(cmd("").startswith("usage"))
            self.assertTrue(cmd("abc maybe").startswith("usage"))
            self.assertIn("no decision", cmd("f" * 16 + " right"))
            conn = sqlite3.connect(Path(d) / "twin.db")
            conn.execute("INSERT INTO decisions (trace_id, span_id, start_time, "
                         "gen_ai_operation_name, gen_ai_agent_id, gen_ai_conversation_id, "
                         "gen_ai_request_model, twin_prompt_version, "
                         "twin_decision_confidence, twin_decision_choice, "
                         "twin_decision_propensity) SELECT ?, ?, 1, 'execute_tool', 't', "
                         "'s', 'm', version, 'sure', 'allow', 1.0 FROM twin_versions",
                         ("a" * 32, "b" * 16))
            conn.commit()
            conn.close()
            self.assertEqual(cmd("b" * 16 + " right"), "verdict recorded")


if __name__ == "__main__":
    unittest.main()
