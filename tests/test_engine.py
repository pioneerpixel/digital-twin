"""The harness-neutral engine called directly, with no harness context
(ADR 0006, TWIN-TDD-002 2.2). Rule behavior through Hermes's hooks is covered
by test_hooks.py; these tests show the core works on its own."""

import json
import tempfile
import unittest
from pathlib import Path

from tests._load import load
from tests.test_hooks import CFG, SURE, URL, new_db

tg = load()
engine, gate = tg.engine, tg.gate
D = gate.Decision


def make(shown_in_full=lambda text: True, **kw):
    e = engine.Engine(CFG, new_db(), shown_in_full=shown_in_full, **kw)
    e.note_user_message("s1", "", model="test-model")
    return e


def rows(conn):
    return conn.execute("SELECT twin_decision_choice, status_code, end_time "
                        "FROM decisions").fetchall()


class TestEngineGate(unittest.TestCase):
    def test_typed_address_allowed_and_logged(self):
        e = make()
        e.note_user_message("s1", f"please read {URL}")
        check = e.check_tool_call("s1", "t1", "c1", "web_extract", {"urls": [URL]})
        self.assertEqual(check, engine.Check(D.ALLOW, None))
        e.tool_finished("c1", "OK")
        self.assertEqual([tuple(r)[:2] for r in rows(e.conn)], [("allow", "OK")])

    def test_unseen_address_blocked_with_hint(self):
        check = make().check_tool_call("s1", "t1", "c1", "web_extract", {"urls": [URL]})
        self.assertIs(check.decision, D.BLOCK)
        self.assertIn("address not seen", check.message)
        self.assertIn(engine.NOT_SEEN_HINT, check.message)

    def test_risky_tool_escalates_with_plain_text(self):
        e = make()
        e.take_sidecar("c1", {"to": "x", "twin": SURE})
        check = e.check_tool_call("s1", "t1", "c1", "send_message", {"to": "x"})
        self.assertIs(check.decision, D.ESCALATE)
        self.assertIsInstance(check.message, str)
        self.assertIn("approval needed for send_message", check.message)

    def test_no_shown_in_full_check_blocks_instead_of_asking(self):
        e = make(shown_in_full=None)
        check = e.check_tool_call("s1", "t1", "c1", "send_message", {"to": "x"})
        self.assertIs(check.decision, D.BLOCK)
        self.assertIn("not be shown in full", check.message)

    def test_shown_in_full_error_blocks(self):
        def broken(text):
            raise RuntimeError
        check = make(shown_in_full=broken).check_tool_call(
            "s1", "t1", "c1", "send_message", {"to": "x"})
        self.assertIs(check.decision, D.BLOCK)

    def test_broken_arguments_block(self):
        e = make()
        e.note_user_message("s1", URL)
        check = e.check_tool_call("s1", "t1", "c1", "web_extract", {"urls": [URL]},
                                  broken=True)
        self.assertIs(check.decision, D.BLOCK)

    def test_wrong_model_blocks(self):
        e = make()
        e.note_user_message("s1", "", model="other-model")
        self.assertIs(e.check_tool_call("s1", "", "c1", "web_search", {}).decision, D.BLOCK)

    def test_engine_raises_rather_than_failing_closed(self):
        """Failing closed is the adapter's job (TWIN-TDD-002 2.3)."""
        e = make()
        e.seen = None
        with self.assertRaises(Exception):
            e.check_tool_call("s1", "t1", "c1", "web_extract", {"urls": [URL]})


class TestEngineSeeding(unittest.TestCase):
    def test_seed_search_and_pages(self):
        e = make()
        e.seed_search("s1", ["https://a.example/x", 5])
        e.seed_pages("s1", [("https://docs.example/p", '<a href="/q">q</a>'),
                            (None, "ignored")])
        self.assertEqual(dict(e.seen_for("s1")),
                         {"https://a.example/x": "search", "https://docs.example/q": "link"})

    def test_sidecar_round_trip(self):
        e = make(wrapped_tools={"tool_call"})
        req = {"tools": [{"type": "function", "function": {"name": "tool_call", "parameters": {
            "type": "object", "properties": {"arguments": {"type": "object"}}}}}]}
        props = e.offer_sidecar(req)["tools"][0]["function"]["parameters"]["properties"]
        self.assertIn("twin", props["arguments"]["properties"])
        self.assertEqual(e.take_sidecar("c9", {"a": 1, "twin": SURE}), {"a": 1})
        self.assertEqual(e.pending["c9"], SURE)


class TestEngineText(unittest.TestCase):
    def test_clean_tool_result_labels(self):
        out = make().clean_tool_result("web_extract", "hello​")
        self.assertIn("tool:web_extract", out)
        self.assertNotIn("​", out)

    def test_filter_reply_can_be_empty(self):
        self.assertEqual(make().filter_reply("<b></b>").strip(), "")

    def test_redact_and_restore(self):
        e = make()
        sent = e.redact("s1", {"messages": [{"role": "user", "content": "mail a@b.example"}]})
        self.assertNotIn("a@b.example", json.dumps(sent))
        resp = {"choices": [{"message": {"content": "to [[EMAIL_1]]"}}]}
        e.restore("s1", resp)
        self.assertEqual(resp["choices"][0]["message"]["content"], "to a@b.example")


class TestEngineStart(unittest.TestCase):
    def test_start_loads_config_and_opens_log(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "twin.toml"
            path.write_text((tg.CONFIG_PATH.parent / "twin.example.toml").read_text())
            cfg, conn = engine.start(path)
            try:
                self.assertTrue((Path(d) / cfg["db_path"]).exists())
            finally:
                conn.close()

    def test_start_raises_on_missing_config(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(Exception):
                engine.start(Path(d) / "twin.toml")


class TestDecisionLogStatusCodes(unittest.TestCase):
    def test_unknown_status_code_stored_as_error(self):
        e = make()
        e.take_sidecar("c1", SURE)
        e.check_tool_call("s1", "t1", "c1", "send_message", {"to": "x"})
        e.tool_finished("c1", "ok")          # a harness word, not a code
        self.assertEqual(rows(e.conn)[0][1], "ERROR")


if __name__ == "__main__":
    unittest.main()
