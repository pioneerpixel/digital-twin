"""Tests for the pre-deployment review fixes (2026-12-12):
C1 approval requests carry the full arguments; H2 streaming, user profile and
YOLO refusals; H3 guard files the twin's user could replace; M1 tool calls per
turn; M2 local and private hosts."""

import os
import pathlib
import tempfile
import unittest
from unittest import mock

from tests._load import load
from tests.test_engine import make
from tests.test_hooks import CFG, OFF, SURE, FakeCtx, call, new_db, wired

tg = load()
engine, gate, addresses, config, hooks = tg.engine, tg.gate, tg.addresses, tg.config, tg.hooks
D = gate.Decision
TOML = ('agent_id = "t"\ndb_path = "%s"\n[release]\nversion = "1"\n'
        'semconv_commit = "c"\nmodel = "m"\npolicy = "p"\n')


class TestC1ApprovalShowsArguments(unittest.TestCase):
    def test_arguments_in_full(self):
        check = make().check_tool_call("s1", "t1", "c1", "save_note",
                                       {"path": "notes/a.md", "content": "hello"})
        self.assertIs(check.decision, D.ESCALATE)
        self.assertIn('Arguments: {"content": "hello", "path": "notes/a.md"}', check.message)

    def test_different_calls_never_share_a_request(self):
        # Hermes keys "always" on tool name + hash of this text: it must differ per call.
        e = make()
        a = e.check_tool_call("s1", "t1", "c1", "save_note", {"path": "notes/a.md"})
        b = e.check_tool_call("s1", "t1", "c2", "save_note",
                              {"path": "plugins/twin-guard/twin.toml"})
        self.assertNotEqual(a.message, b.message)

    def test_invisible_characters_shown_as_escapes(self):
        check = make().check_tool_call("s1", "t1", "c1", "save_note",
                                       {"path": "notes/a​.md x\U000e0041"})
        self.assertIn("a\\u200b.md\\u00a0x\\U000e0041", check.message)
        self.assertNotIn("​", check.message)

    def test_blank_letters_and_ignorables_shown_as_escapes(self):
        shown = engine.shown_args({"p": "notes\u3164.txt", "to": "al\ufe0fice\u034f\u2800"})
        for esc in ("\\u3164", "\\ufe0f", "\\u034f", "\\u2800"):
            self.assertIn(esc, shown)

    def test_non_ascii_text_stays_readable(self):
        self.assertEqual(engine.shown_args({"q": "Bücher"}), '{"q": "Bücher"}')

    def test_too_long_to_show_is_blocked(self):
        check = make().check_tool_call("s1", "t1", "c1", "save_note",
                                       {"content": "x" * engine.ARGS_MAX})
        self.assertIs(check.decision, D.BLOCK)
        self.assertIn("too long to show in full", check.message)

    def test_allowed_calls_unchanged(self):
        e = make()
        e.note_user_message("s1", "read https://docs.example/a")
        check = e.check_tool_call("s1", "t1", "c1", "web_extract",
                                  {"urls": ["https://docs.example/a"]})
        self.assertEqual(check, engine.Check(D.ALLOW, None))


class TestC1RuleKey(unittest.TestCase):
    def test_approval_carries_a_per_call_rule_key(self):
        ctx, _ = wired()
        a = call(ctx, "send_message", {"to": "x", "twin": SURE}, call_id="c1")
        b = call(ctx, "send_message", {"to": "y", "twin": SURE}, call_id="c2")
        again = call(ctx, "send_message", {"to": "x", "twin": SURE}, call_id="c3")
        self.assertEqual(a["action"], "approve")
        self.assertTrue(a["rule_key"].startswith("twin-guard:send_message:"))
        self.assertNotEqual(a["rule_key"], b["rule_key"])
        self.assertEqual(a["rule_key"], again["rule_key"])     # same call, same answer
        self.assertNotEqual(a["rule_key"], "send_message")    # never Hermes's bare default
        reworded = call(ctx, "send_message", {"to": "x", "twin": dict(SURE, summary="other")},
                        call_id="c4")
        self.assertNotEqual(reworded["message"], a["message"])
        self.assertEqual(reworded["rule_key"], a["rule_key"])  # summary is not part of the key


class TestH2BlockedTools(unittest.TestCase):
    def test_blocked_even_when_sure(self):
        ctx, _ = wired()
        for tool in ("terminal", "write_file", "execute_code", "browser_navigate",
                     "delegate_task", "cronjob", "read_file"):
            with self.subTest(tool=tool):
                res = call(ctx, tool, {"x": 1, "twin": SURE})
                self.assertEqual(res["action"], "block")
                self.assertIn("switched off", res["message"])

    def test_any_browser_tool_blocked(self):
        ctx, _ = wired()
        res = call(ctx, "browser_hover", {"x": 1, "twin": SURE})
        self.assertEqual(res["action"], "block")

    def test_engine_blocks_by_name_and_prefix(self):
        e = engine.Engine(CFG, new_db(), shown_in_full=lambda t: True,
                          blocked_tools={"terminal"}, blocked_prefixes=("browser_",))
        e.note_user_message("s1", "", model="test-model")
        for tool in ("terminal", "browser_new"):
            with self.subTest(tool=tool):
                self.assertIs(e.check_tool_call("s1", "t1", tool, tool, {}).decision, D.BLOCK)
        self.assertIs(e.check_tool_call("s1", "t1", "c9", "save_note", {}).decision,
                      D.ESCALATE)

    def test_web_and_memory_tools_not_blocked(self):
        for tool in ("web_search", "web_extract", "memory", "skill_manage", "skill_view"):
            self.assertNotIn(tool, hooks.BLOCKED_TOOLS)


class TestH1Preflight(unittest.TestCase):
    @staticmethod
    def preflight():
        import importlib.util
        path = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "preflight.py"
        spec = importlib.util.spec_from_file_location("twin_preflight", path)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    @staticmethod
    def manager(**plugin):
        from types import SimpleNamespace as NS
        base = dict(manifest=NS(name="twin-guard"), error=None, enabled=True,
                    hooks_registered=["pre_llm_call", "pre_tool_call", "post_tool_call",
                                      "transform_tool_result", "transform_llm_output"],
                    middleware_registered=["llm_request", "llm_execution", "tool_request"])
        base.update(plugin)
        return NS(_plugins={"twin-guard": NS(**base)})

    def test_fully_wired_passes(self):
        self.assertEqual(self.preflight().problems(self.manager()), [])

    def test_failures(self):
        pf = self.preflight()
        from types import SimpleNamespace as NS
        self.assertIn("not loaded", pf.problems(NS(_plugins={}))[0])
        self.assertIn("failed to load", pf.problems(self.manager(error="ImportError: x"))[0])
        self.assertIn("not enabled", pf.problems(self.manager(enabled=False))[0])
        closed = pf.problems(self.manager(
            hooks_registered=["pre_tool_call", "transform_llm_output"],
            middleware_registered=["llm_execution"]))
        self.assertIn("fail-closed mode", closed[0])
        one = self.manager()._plugins["twin-guard"]
        two = NS(_plugins={"a": one, "b": one})
        self.assertIn("keep exactly one", pf.problems(two)[0])


class TestM1ToolCallsPerTurn(unittest.TestCase):
    def test_default(self):
        self.assertEqual(CFG["max_tool_calls_per_turn"], config.MAX_TOOL_CALLS_DEFAULT)

    def test_bad_values_refused(self):
        for bad in ("0", "-1", "1.5", "true", '"5"'):
            with self.subTest(bad=bad), self.assertRaises(config.ConfigError):
                config.parse(f"max_tool_calls_per_turn = {bad}\n" + TOML % "t.db")

    def test_blocks_past_the_cap_and_resets_next_turn(self):
        cfg = config.parse("max_tool_calls_per_turn = 2\n" + TOML % "t.db")
        conn = tg.decision_log.open_db(":memory:")
        tg.decision_log.record_release(conn, cfg["release"])
        e = engine.Engine(cfg, conn, shown_in_full=lambda t: True)
        e.note_user_message("s1", "", model="m")
        got = [e.check_tool_call("s1", "t1", f"c{i}", "x", {}).decision for i in range(3)]
        self.assertEqual(got, [D.ESCALATE, D.ESCALATE, D.BLOCK])
        self.assertIn("limit of 2 tool calls",
                      e.check_tool_call("s1", "t1", "c9", "x", {}).message)
        self.assertIs(e.check_tool_call("s1", "t2", "d1", "x", {}).decision, D.ESCALATE)
        blocked = conn.execute("SELECT count(*) FROM decisions "
                               "WHERE twin_decision_choice = 'block'").fetchone()[0]
        self.assertEqual(blocked, 2)    # blocks are logged like any decision


    def test_no_turn_id_is_not_capped(self):
        cfg = config.parse("max_tool_calls_per_turn = 2\n" + TOML % "t.db")
        conn = tg.decision_log.open_db(":memory:")
        tg.decision_log.record_release(conn, cfg["release"])
        e = engine.Engine(cfg, conn, shown_in_full=lambda t: True)
        e.note_user_message("s1", "", model="m")
        got = {e.check_tool_call("s1", "", f"c{i}", "x", {}).decision for i in range(5)}
        self.assertEqual(got, {D.ESCALATE})

    def test_per_turn_state_is_bounded(self):
        e = make()
        with mock.patch.object(engine, "KEEP_TURNS", 3):
            for i in range(10):
                e.check_tool_call("s1", f"t{i}", f"c{i}", "x", {})
        self.assertEqual(list(e.calls), ["t7", "t8", "t9"])
        self.assertEqual(list(e.traces), ["t7", "t8", "t9"])


class TestM2PublicHosts(unittest.TestCase):
    def test_is_public_host(self):
        for host in ("docs.example", "example.com", "8.8.8.8", "2606:4700::1111"):
            with self.subTest(host=host):
                self.assertTrue(addresses.is_public_host(host))
        for host in ("127.0.0.1", "10.0.0.5", "192.168.1.1", "169.254.169.254",
                     "100.64.0.7", "::1", "fe80::1", "::ffff:127.0.0.1", "224.0.0.1",
                     "0.0.0.0", "localhost", "a.localhost", "printer.local", "box.lan",
                     "svc.internal", "x.home.arpa", "node.tail1234.ts.net", "intranet",
                     "127.1", "2130706433", "0x7f.1", "localhost.localdomain", "router.home",
                     "a.test", "x.invalid", "1.0.0.127.in-addr.arpa", "", None):
            with self.subTest(host=host):
                self.assertFalse(addresses.is_public_host(host))

    def test_search_result_on_private_host_blocked(self):
        e = make()
        url = "http://100.64.0.7:8080/api"
        e.seed_search("s1", [url])
        e.take_sidecar("c1", {"urls": [url], "twin": SURE})
        check = e.check_tool_call("s1", "t1", "c1", "web_extract", {"urls": [url]})
        self.assertIs(check.decision, D.BLOCK)
        self.assertIn("not on the public internet", check.message)

    def test_page_link_to_loopback_blocked(self):
        e = make()
        e.seed_pages("s1", [("https://docs.example/a", "see http://127.0.0.1/admin")])
        check = e.check_tool_call("s1", "t1", "c1", "web_extract",
                                  {"urls": ["http://127.0.0.1/admin"]})
        self.assertIs(check.decision, D.BLOCK)

    def test_principal_may_name_a_local_host(self):
        e = make()
        e.note_user_message("s1", "read http://192.168.1.10/notes")
        check = e.check_tool_call("s1", "t1", "c1", "web_extract",
                                  {"urls": ["http://192.168.1.10/notes"]})
        self.assertIs(check.decision, D.ALLOW)


class TestH2Refusals(unittest.TestCase):
    def test_streaming_on(self):
        self.assertEqual(tg.streaming_on({}), [])
        self.assertEqual(tg.streaming_on({"streaming": {"enabled": False},
                                          "display": {"streaming": "off"}}), [])
        self.assertEqual(tg.streaming_on({"streaming": {"enabled": True},
                                          "display": {"streaming": "yes"}}),
                         ["streaming.enabled", "display.streaming"])

    def test_streaming_scalar_counts(self):
        self.assertEqual(tg.streaming_on({"streaming": True}), ["streaming.enabled"])
        self.assertEqual(tg.streaming_on({"streaming": "off", "display": {"x": 1}}), [])

    def test_yolo_inside_hermes(self):
        import sys, types
        def run(approval):
            tools = types.ModuleType("tools")
            tools.approval = approval
            with mock.patch.dict(sys.modules, {"hermes_cli": types.ModuleType("hermes_cli"),
                                               "tools": tools, "tools.approval": approval}):
                return hooks.hermes_yolo_on()
        for value in (True, False):
            approval = types.ModuleType("tools.approval")
            approval.is_approval_bypass_active = lambda value=value: value
            with self.subTest(value=value):
                self.assertIs(run(approval), value)
        self.assertTrue(run(types.ModuleType("tools.approval")))   # can't tell: on
        broken = types.ModuleType("tools.approval")
        def boom():
            raise RuntimeError
        broken.is_approval_bypass_active = boom
        self.assertTrue(run(broken))

    def test_approvals_bypassed(self):
        self.assertEqual(tg.approvals_bypassed({}), [])
        self.assertEqual(tg.approvals_bypassed({"approvals": {"mode": "smart",
                                                              "cron_mode": " Deny "}}), [])
        for mode in (False, "off", " OFF "):
            with self.subTest(mode=mode):
                self.assertEqual(tg.approvals_bypassed({"approvals": {"mode": mode}}),
                                 ["approvals.mode"])
        for cron in ("approve", "allow", "yes", "off", False, True, "maybe", None):
            with self.subTest(cron=cron):
                self.assertEqual(tg.approvals_bypassed({"approvals": {"cron_mode": cron}}),
                                 ["approvals.cron_mode"])

    def test_register_refuses_cron_auto_approve(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % "t.db")
            ctx = FakeCtx()
            tg.register(ctx, config_path=path,
                        hermes_config=dict(OFF, approvals={"cron_mode": "approve"}))
            self.assertIn("approvals.cron_mode",
                          ctx.hooks["pre_tool_call"][0](tool_name="x")["message"])

    def test_user_profile_on_unless_explicitly_off(self):
        self.assertEqual(tg.user_profile_on({}), ["memory.user_profile_enabled"])
        self.assertEqual(tg.user_profile_on({"memory": {"user_profile_enabled": None}}),
                         ["memory.user_profile_enabled"])
        self.assertEqual(tg.user_profile_on({"memory": {"user_profile_enabled": False}}), [])
        self.assertEqual(tg.user_profile_on({"memory": {"user_profile_enabled": False},
                                             "user_profile_enabled": True}),
                         ["user_profile_enabled"])

    def test_register_refuses(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % "t.db")
            for hermes, word in ((dict(OFF, streaming={"enabled": True}), "streaming"),
                                 (dict(OFF, memory={"write_approval": True}), "user_profile")):
                with self.subTest(word=word):
                    ctx = FakeCtx()
                    tg.register(ctx, config_path=path, hermes_config=hermes)
                    self.assertEqual(sorted(ctx.middleware), ["llm_execution"])
                    msg = ctx.hooks["pre_tool_call"][0](tool_name="x")["message"]
                    self.assertIn(word, msg)

    def test_yolo_turns_escalate_into_block(self):
        ctx, guard = wired()
        guard.yolo_on = lambda: True
        res = call(ctx, "send_message", {"to": "x", "twin": SURE})
        self.assertEqual(res["action"], "block")
        self.assertIn("YOLO", res["message"])

    def test_yolo_leaves_allow_alone(self):
        ctx, guard = wired()
        guard.yolo_on = lambda: True
        ctx.hooks["pre_llm_call"][0](session_id="s1", model="test-model",
                                     user_message="read https://docs.example/a")
        self.assertIsNone(call(ctx, "web_extract", {"urls": ["https://docs.example/a"]}))

    def test_yolo_off_outside_hermes(self):
        self.assertFalse(hooks.hermes_yolo_on())


class TestH3GuardFiles(unittest.TestCase):
    def test_writable_file_found(self):
        with tempfile.TemporaryDirectory() as d:
            f = pathlib.Path(d, "twin.toml")
            f.write_text("x")
            self.assertIn(str(f), tg.replaceable([d]))

    def test_missing_file_in_writable_dir_counts(self):
        # the twin could create it (a planted .env is loaded at the next start)
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(tg.replaceable([pathlib.Path(d, ".env")]),
                             [str(pathlib.Path(d, ".env"))])

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() != 0, "POSIX, not root")
    def test_missing_path_without_writable_parent_ignored(self):
        self.assertEqual(tg.replaceable(["/no/such/path/twin-guard"]), [])

    @unittest.skipUnless(hasattr(os, "geteuid") and os.geteuid() != 0, "POSIX, not root")
    def test_read_only_tree_under_renamable_ancestor_counts(self):
        with tempfile.TemporaryDirectory() as d:
            plugin = pathlib.Path(d, "plugins", "twin-guard")
            plugin.mkdir(parents=True)
            (plugin / "engine.py").write_text("x")
            os.chmod(plugin / "engine.py", 0o444)
            os.chmod(plugin, 0o555)
            os.chmod(plugin.parent, 0o555)
            try:
                # d is ours and writable, so plugins/ could be moved aside
                self.assertEqual(tg.replaceable([plugin]), [str(plugin)])
            finally:
                for q in (plugin.parent, plugin, plugin / "engine.py"):
                    os.chmod(q, 0o755)

    def test_nothing_writable_passes(self):
        with tempfile.TemporaryDirectory() as d:
            plugin = pathlib.Path(d, "twin-guard")
            plugin.mkdir()
            (plugin / "engine.py").write_text("x")
            with mock.patch.object(tg.os, "access", return_value=False):
                self.assertEqual(tg.replaceable([plugin]), [])
            # only one ancestor's parent writable: the tree counts
            target = str(plugin.parent.parent)
            with mock.patch.object(tg.os, "access", side_effect=lambda q, m: str(q) == target):
                self.assertEqual(tg.replaceable([plugin]), [str(plugin)])

    def test_limit(self):
        with tempfile.TemporaryDirectory() as d:
            for i in range(5):
                pathlib.Path(d, f"f{i}").write_text("x")
            self.assertEqual(len(tg.replaceable([d], limit=2)), 2)

    def test_python_code_paths_cover_sys_path(self):
        import sys
        paths = tg._python_code_paths()
        for entry in sys.path:
            if entry:
                self.assertIn(entry, paths)

    def test_live_checks_refuse_root(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % "/var/lib/twin/t.db")
            with mock.patch.object(tg.os, "geteuid", create=True, return_value=0):
                with self.assertRaisesRegex(config.ConfigError, "root"):
                    tg._live_checks(path)

    def test_live_checks_refuse_db_in_plugin_dir(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % "t.db")
            with mock.patch.object(tg.os, "geteuid", create=True, return_value=1000):
                with self.assertRaisesRegex(config.ConfigError, "outside the plugin"):
                    tg._live_checks(path)

    def test_live_checks_refuse_writable_files(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as data:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % (pathlib.Path(data, "t.db").as_posix()))
            with mock.patch.object(tg.os, "geteuid", create=True, return_value=1000), \
                    mock.patch.dict(os.environ, {"HERMES_HOME": data}):
                with self.assertRaisesRegex(config.ConfigError, "no Hermes config"):
                    tg._live_checks(path)
                pathlib.Path(data, "config.yaml").write_text("x")
                with self.assertRaisesRegex(config.ConfigError, "could change twin-guard"):
                    tg._live_checks(path)

    def test_test_home_needs_flag_and_tmp(self):
        with mock.patch.dict(os.environ, {"TWIN_GUARD_TEST_HOME": "1"}):
            self.assertFalse(tg._test_home("/home/twin/.hermes"))
            if os.name == "posix":
                self.assertTrue(tg._test_home("/tmp/it-home"))
        with mock.patch.dict(os.environ, {"TWIN_GUARD_TEST_HOME": ""}):
            self.assertFalse(tg._test_home("/tmp/it-home"))

    def test_register_without_arguments_runs_live_checks_and_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML % "t.db")
            ctx = FakeCtx()
            with mock.patch.object(tg, "CONFIG_PATH", path), \
                    mock.patch.object(tg.os, "geteuid", create=True, return_value=1000):
                tg.register(ctx)
            self.assertEqual(sorted(ctx.middleware), ["llm_execution"])
            self.assertIn("outside the plugin",
                          ctx.hooks["pre_tool_call"][0](tool_name="x")["message"])


if __name__ == "__main__":
    unittest.main()
