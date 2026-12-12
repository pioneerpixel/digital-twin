"""Tests for the self-learning start-up check (TWIN-SR-DC-04; TWIN-TDD-001 2.11).

Hermes 0.19.0 background review and curator write memory and skills on their own.
Until the review path exists, twin-guard refuses to start while either is on.
"""

import pathlib
import tempfile
import unittest

from tests._load import load
from tests.test_hooks import OFF, FakeCtx

tg = load()

ALL = ["memory.nudge_interval", "skills.creation_nudge_interval", "curator.enabled"]
TOML = ('agent_id = "t"\ndb_path = "t.db"\n[release]\nversion = "1"\n'
        'semconv_commit = "c"\nmodel = "m"\npolicy = "p"\n')


def cfg(memory=0, skills=0, curator=False, approve=True):
    return {"memory": {"nudge_interval": memory, "write_approval": approve},
            "skills": {"creation_nudge_interval": skills, "write_approval": approve},
            "curator": {"enabled": curator}}


class TestSelfLearningOn(unittest.TestCase):
    def test_DC_04_defaults_count_as_on(self):
        self.assertEqual(tg.self_learning_on({}), ALL)
        self.assertEqual(tg.self_learning_on(None), ALL)
        self.assertEqual(tg.self_learning_on({"memory": "x", "skills": [], "curator": 1}), ALL)

    def test_DC_04_all_off(self):
        self.assertEqual(tg.self_learning_on(cfg()), [])
        self.assertEqual(tg.self_learning_on(cfg(memory="0", skills=-1, curator=None)), [])

    def test_DC_04_nudge_values_follow_hermes_int(self):
        # Hermes runs int(value) and keeps 10 when that fails, so junk means on.
        for value in (1, "10", True, "off", "0.5", None, [0]):
            with self.subTest(value=value):
                self.assertEqual(tg.self_learning_on(cfg(memory=value)),
                                 ["memory.nudge_interval"])
        self.assertEqual(tg.self_learning_on(cfg(memory=False)), [])   # int(False) == 0

    def test_DC_04_curator_follows_hermes_bool(self):
        # Hermes uses bool(enabled): any non-empty string, "false" included, is on.
        for value in (True, "false", "no", "0", 1):
            with self.subTest(value=value):
                self.assertEqual(tg.self_learning_on(cfg(curator=value)), ["curator.enabled"])
        for value in (False, 0, None, ""):
            with self.subTest(value=value):
                self.assertEqual(tg.self_learning_on(cfg(curator=value)), [])

    def test_DC_04_register_refuses_when_on(self):
        with tempfile.TemporaryDirectory() as d:
            path = pathlib.Path(d, "twin.toml")
            path.write_text(TOML)
            for key, section in (("memory", {"nudge_interval": 10, "write_approval": True}),
                                 ("skills", {"creation_nudge_interval": 10, "write_approval": True}),
                                 ("curator", {"enabled": True}),
                                 ("memory", {"nudge_interval": 0, "write_approval": "false"}),
                                 ("skills", {"creation_nudge_interval": 0})):
                with self.subTest(key=key):
                    ctx = FakeCtx()
                    tg.register(ctx, config_path=path, hermes_config=dict(OFF, **{key: section}))
                    self.assertEqual(sorted(ctx.middleware), ["llm_execution"])   # stub only
                    result = ctx.hooks["pre_tool_call"][0](tool_name="memory")
                    self.assertEqual(result["action"], "block")
                    self.assertIn(key, result["message"])
            ok = FakeCtx()
            tg.register(ok, config_path=path, hermes_config=OFF)
            self.assertIn("llm_request", ok.middleware)


class TestWriteApproval(unittest.TestCase):
    def test_DC_04_missing_counts_as_off(self):
        both = ["memory.write_approval", "skills.write_approval"]
        self.assertEqual(tg.write_approval_off({}), both)
        self.assertEqual(tg.write_approval_off(None), both)

    def test_DC_04_values_follow_hermes_normalize(self):
        # tools/write_approval.py: a real bool, or on/true/yes/1/approve/enabled.
        for value in (True, "on", " TRUE ", "yes", "1", "approve", "enabled"):
            with self.subTest(value=value):
                self.assertEqual(tg.write_approval_off(cfg(approve=value)), [])
        for value in (False, "false", "off", 1, None, "", ["on"]):
            with self.subTest(value=value):
                self.assertEqual(len(tg.write_approval_off(cfg(approve=value))), 2)

    def test_DC_04_example_lists_memory_and_skill_tools_as_low_risk(self):
        import tomllib
        path = pathlib.Path(tg.__file__).with_name("twin.example.toml")
        tools = tomllib.loads(path.read_text())["tools"]
        for name in ("memory", "skill_manage"):
            with self.subTest(tool=name):
                self.assertTrue(tg.gate.is_low_risk(tools[name]))


if __name__ == "__main__":
    unittest.main()
