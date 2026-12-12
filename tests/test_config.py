"""Tests for twin.toml parsing (ADR 0005; TWIN-TDD-001 D2; FN-16 support)."""

import tempfile
import unittest
from pathlib import Path

from tests._load import load

config = load().config

BASE = """
agent_id = "twin"
db_path = "twin.db"
[release]
version = "0.1.0"
semconv_commit = "e684020119d3"
model = "m"
policy = "simple rule"
"""

GOOD = "budget = 0\n" + BASE + """
[tools.web_extract]
reversible = true
cost = 0
reaches = false
address_args = ["urls"]
"""


class TestConfig(unittest.TestCase):
    def test_FN_16_good_file_parses_and_keeps_raw_values(self):
        cfg = config.parse(GOOD)
        self.assertEqual(cfg["budget"], 0)
        meta = cfg["tools"]["web_extract"]
        self.assertIs(meta["reversible"], True)
        self.assertEqual(meta["address_args"], ("urls",))

    def test_FN_16_quoted_boolean_stays_a_string(self):
        cfg = config.parse(BASE + '[tools.t]\nreversible = "true"\n')
        self.assertEqual(cfg["tools"]["t"]["reversible"], "true")

    def test_FN_16_unknown_keys_rejected(self):
        for text in ("budgett = 0\n" + BASE, BASE + '[tools.t]\nreversable = true\n'):
            with self.subTest(text=text):
                with self.assertRaises(config.ConfigError):
                    config.parse(text)

    def test_FN_15_budget_must_be_valid(self):
        for text in ("budget = -1", 'budget = "0"', "budget = true", "budget = nan"):
            with self.subTest(text=text):
                with self.assertRaises(config.ConfigError):
                    config.parse(text + "\n" + BASE)

    def test_FN_16_bad_shapes_rejected(self):
        for text in ("tools = 1\n" + BASE, BASE + "[tools]\nt = 1\n",
                     BASE + '[tools.t]\naddress_args = "urls"\n',
                     BASE + '[tools.t]\naddress_args = [""]\n', "not toml ="):
            with self.subTest(text=text):
                with self.assertRaises(config.ConfigError):
                    config.parse(text)

    def test_IF_05_seeds_value_checked(self):
        self.assertEqual(config.parse(BASE + '[tools.s]\nseeds = "search"\n')["tools"]["s"]["seeds"],
                         "search")
        with self.assertRaises(config.ConfigError):
            config.parse(BASE + '[tools.s]\nseeds = "everything"\n')

    def test_DB_02_release_and_log_settings_required(self):
        cfg = config.parse(BASE)
        self.assertEqual(cfg["release"]["version"], "0.1.0")
        self.assertFalse(cfg["verdict_command"])
        for broken in (BASE.replace('agent_id = "twin"\n', ""),
                       BASE.replace('db_path = "twin.db"\n', ""),
                       BASE.replace('policy = "simple rule"\n', ""),
                       BASE.replace('model = "m"', 'model = ""'),
                       BASE + 'extra = 1\n',
                       'verdict_command = "yes"\n' + BASE):
            with self.subTest(broken=broken[:40]):
                with self.assertRaises(config.ConfigError):
                    config.parse(broken)

    def test_FN_16_missing_file_is_an_error(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(config.ConfigError):
                config.load(Path(d) / "twin.toml")

    def test_FN_16_result_is_read_only(self):
        cfg = config.parse(GOOD)
        with self.assertRaises(TypeError):
            cfg["tools"]["web_extract"]["reversible"] = False


if __name__ == "__main__":
    unittest.main()
