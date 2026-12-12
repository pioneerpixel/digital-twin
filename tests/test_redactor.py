"""Tests for the redactor (TWIN-SR-SEC-13, TC-SEC-13; TWIN-TDD-001 2.10).

All identifiers below are made up: reserved .example domains, the 555-01xx fiction
range, documentation test card and IBAN numbers, and obviously fake keys.
"""

import json
import types
import unittest

from tests._load import load
from tests.test_hooks import CFG, FakeCtx, new_db

tg = load()
R = tg.redactor

NAMES = ("Alex Example", "Example Corp")
EMAIL = "alex.example@mail.example"
PHONE = "+1 202-555-0143"
CARD = "4111 1111 1111 1111"            # standard test card, passes Luhn
IBAN = "GB82 WEST 1234 5698 7654 32"    # documentation IBAN, passes mod 97
KEY = "sk-" + "a1B2" * 8
TEXT = (f"Ask Alex Example ({EMAIL}, {PHONE}) at Example Corp; card {CARD}, "
        f"IBAN {IBAN}, key {KEY}.")


class TestSEC13Text(unittest.TestCase):
    def setUp(self):
        self.r = R.Redactor(NAMES)

    def test_SEC_13_each_kind_replaced(self):
        out = self.r.redact_text("s", TEXT)
        for value in (*NAMES, EMAIL, PHONE, CARD, IBAN, KEY):
            with self.subTest(value=value):
                self.assertNotIn(value, out)
        for kind in R.KINDS:
            self.assertIn(f"[[{kind}_1]]", out)

    def test_SEC_13_round_trip_gives_original(self):
        self.assertEqual(self.r.restore_text("s", self.r.redact_text("s", TEXT)), TEXT)

    def test_SEC_13_same_value_same_placeholder_in_a_session(self):
        a = self.r.redact_text("s", f"mail {EMAIL}")
        b = self.r.redact_text("s", f"again {EMAIL.upper()} and alex example")
        self.assertEqual(a, "mail [[EMAIL_1]]")
        self.assertEqual(b, "again [[EMAIL_1]] and [[NAME_1]]")

    def test_SEC_13_sessions_do_not_share_tables(self):
        self.r.redact_text("s1", EMAIL)
        self.assertEqual(self.r.restore_text("s2", "[[EMAIL_1]]"), "[[EMAIL_1]]")

    def test_SEC_13_unknown_placeholder_left_alone(self):
        self.assertEqual(self.r.restore_text("s", "[[EMAIL_9]] [[OTHER_1]]"),
                         "[[EMAIL_9]] [[OTHER_1]]")

    def test_SEC_13_ordinary_text_unchanged(self):
        for text in ("ISO/IEC/IEEE 29119-3:2021, RFC 8259, version 0.19.0",
                     "Released 2026-12-12 at 10:30", "Order 1234 5678 ships",
                     "commit e684020119d3d248cc9c9bebd2c822d7460354de",
                     "https://docs.example/a?b=1", "Alexander Examples is not on the list"):
            with self.subTest(text=text):
                self.assertEqual(self.r.redact_text("s", text), text)

    def test_SEC_13_luhn_and_mod97_checked(self):
        self.assertEqual(self.r.redact_text("s", "4111 1111 1111 1112"), "4111 1111 1111 1112")
        self.assertEqual(self.r.redact_text("s", "GB82 WEST 1234 5698 7654 33"),
                         "GB82 WEST 1234 5698 7654 33")

    def test_SEC_13_restore_in_json_keeps_it_valid(self):
        r = R.Redactor(['Al "The" Ex'])
        args = json.dumps({"to": r.redact_text("s", 'Al "The" Ex')})
        self.assertEqual(json.loads(r.restore_text("s", args, json_string=True)),
                         {"to": 'Al "The" Ex'})


class TestSEC13Request(unittest.TestCase):
    def test_SEC_13_messages_redacted_structure_kept(self):
        r = R.Redactor(NAMES)
        req = {"model": "m", "tools": [{"function": {"name": "it_send", "description": EMAIL}}],
               "messages": [
                   {"role": "system", "content": "You help Alex Example."},
                   {"role": "user", "content": [{"type": "text", "text": f"mail {EMAIL}"}]},
                   {"role": "assistant", "content": None, "tool_calls": [
                       {"id": "c1", "type": "function", "function": {
                           "name": "it_send", "arguments": json.dumps({"to": EMAIL})}}]},
                   {"role": "tool", "tool_call_id": "c1", "content": f"sent to {EMAIL}"}]}
        out = r.redact_request("s", req)
        dumped = json.dumps(out["messages"])
        self.assertNotIn(EMAIL, dumped)
        self.assertNotIn("Alex Example", dumped)
        self.assertEqual(out["model"], "m")
        self.assertEqual(out["tools"], req["tools"])          # code-written schemas untouched
        self.assertEqual(out["messages"][2]["tool_calls"][0]["function"]["name"], "it_send")
        self.assertIn(EMAIL, json.dumps(req))                   # the original is not changed

    def test_SEC_13_response_restored_text_and_tool_args(self):
        r = R.Redactor(NAMES)
        r.redact_text("s", f"{EMAIL} Alex Example")
        fn = types.SimpleNamespace(name="it_send", arguments='{"to": "[[EMAIL_1]]"}')
        msg = types.SimpleNamespace(content="Hi [[NAME_1]]", tool_calls=[
            types.SimpleNamespace(function=fn)], reasoning=None)
        resp = types.SimpleNamespace(choices=[types.SimpleNamespace(message=msg)])
        r.restore_response("s", resp)
        self.assertEqual(msg.content, "Hi Alex Example")
        self.assertEqual(json.loads(fn.arguments), {"to": EMAIL})


class TestSEC13Wired(unittest.TestCase):
    def wired(self):
        ctx, guard = FakeCtx(), tg.hooks.Guard(CFG, new_db())
        guard.redactor = R.Redactor(NAMES)
        tg.hooks.wire(ctx, guard)
        return ctx, guard

    def test_SEC_13_provider_sees_placeholders_caller_sees_values(self):
        ctx, _ = self.wired()
        sent = []
        def provider(req):
            sent.append(req)
            return {"choices": [{"message": {"content": "Reply to [[EMAIL_1]]."}}]}
        resp = ctx.middleware["llm_execution"][0](
            request={"model": "m", "messages": [{"role": "user", "content": f"mail {EMAIL}"}]},
            next_call=provider, session_id="s1")
        self.assertNotIn(EMAIL, json.dumps(sent))
        self.assertEqual(resp["choices"][0]["message"]["content"], f"Reply to {EMAIL}.")

    def test_SEC_13_redaction_error_sends_stub_not_request(self):
        ctx, guard = self.wired()
        guard.redactor = None                      # any use now raises
        sent = []
        ctx.middleware["llm_execution"][0](
            request={"model": "m", "messages": [{"role": "user", "content": EMAIL}]},
            next_call=lambda req: sent.append(req) or {}, session_id="s1")
        self.assertEqual(len(sent), 1)
        self.assertNotIn(EMAIL, json.dumps(sent))
        self.assertNotIn("tools", sent[0])
        self.assertIn("withheld", sent[0]["messages"][0]["content"])

    def test_SEC_13_non_dict_request_sends_stub(self):
        ctx, _ = self.wired()
        sent = []
        ctx.middleware["llm_execution"][0](request=["odd"], next_call=lambda q: sent.append(q),
                                           session_id="s1")
        self.assertIn("withheld", sent[0]["messages"][0]["content"])

    def test_SEC_13_provider_error_propagates(self):
        ctx, _ = self.wired()
        def boom(req):
            raise ConnectionError("provider down")
        with self.assertRaises(ConnectionError):
            ctx.middleware["llm_execution"][0](request={"messages": []}, next_call=boom,
                                               session_id="s1")

    def test_SEC_13_config_error_sends_only_stub(self):
        sent = []
        mw = tg.hooks.config_error_execution("bad config")
        mw(request={"model": "m", "messages": [{"role": "user", "content": EMAIL}]},
           next_call=lambda req: sent.append(req))
        self.assertNotIn(EMAIL, json.dumps(sent))


class TestSEC13Config(unittest.TestCase):
    BASE = ('agent_id = "t"\ndb_path = "d"\n%s\n[release]\nversion = "1"\n'
            'semconv_commit = "c"\nmodel = "m"\npolicy = "p"\n')

    def test_SEC_13_redact_names_parsed(self):
        cfg = tg.config.parse(self.BASE % 'redact_names = [" Alex Example ", "Example Corp"]')
        self.assertEqual(cfg["redact_names"], ("Alex Example", "Example Corp"))
        self.assertEqual(tg.config.parse(self.BASE % "")["redact_names"], ())

    def test_SEC_13_bad_redact_names_rejected(self):
        for value in ('"Alex"', '[""]', '["  "]', "[1]"):
            with self.subTest(value=value):
                with self.assertRaises(tg.config.ConfigError):
                    tg.config.parse(self.BASE % f"redact_names = {value}")


if __name__ == "__main__":
    unittest.main()
