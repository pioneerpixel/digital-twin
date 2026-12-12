"""Tests for the output filter (TWIN-SR-SEC-03, TC-SEC-03; TWIN-TDD-001 2.7) and the
Tool Search bridge handling (TWIN-TDD-001 2.8, decision T1)."""

import unittest

from tests._load import load
from tests.test_hooks import CFG, SURE, URL, call, wired

tg = load()
of, config, sidecar = tg.output_filter, tg.config, tg.sidecar

HOSTS = {"docs.example", "xn--bcher-kva.example"}


def f(text):
    return of.filter_output(text, HOSTS)


class TestSEC03Images(unittest.TestCase):
    def test_SEC_03_remote_images_removed_whatever_the_host(self):
        for text in ("![chart](https://evil.example/c.png?leak=1)",
                     '![logo](https://docs.example/i.png "title")',
                     "<img src='https://docs.example/i.png' alt='logo'>",
                     '<IMG SRC="https://evil.example/p.gif">'):
            with self.subTest(text=text):
                out = f(text)
                self.assertNotIn("](", out)
                self.assertNotIn("<img", out.lower())
                self.assertNotIn("https://", out)
                self.assertIn("not shown", out)

    def test_SEC_03_image_inside_a_link(self):
        out = f("[![x](https://evil.example/i.png)](https://docs.example/a)")
        self.assertIn("hxxps://evil[.]example/i.png", out)
        self.assertIn("(https://docs.example/a)", out)


class TestSEC03Links(unittest.TestCase):
    def test_SEC_03_allowlisted_link_shown_in_full(self):
        self.assertEqual(f("See [the guide](https://docs.example/g?a=1&b=2#x)."),
                         "See the guide (https://docs.example/g?a=1&b=2#x).")
        self.assertEqual(f("<https://docs.example/a>"), "https://docs.example/a")
        self.assertEqual(f('<a href="https://docs.example/a">doc</a>'),
                         "doc (https://docs.example/a)")

    def test_SEC_03_other_hosts_defanged_not_clickable(self):
        cases = {
            "[this](https://evil.example/p?d=secret)": "this (hxxps://evil[.]example/p?d=secret)",
            "go to https://evil.example/x.": "go to hxxps://evil[.]example/x.",
            "www.evil.example/x": "hxxp://www[.]evil[.]example/x",
            '<a href="http://evil.example/">click</a>': "click (hxxp://evil[.]example/)",
            "https://sub.docs.example/": "hxxps://sub[.]docs[.]example/",
            "https://user@docs.example/": "hxxps://user[@]docs[.]example/",
            "https://docs.example:8443/": "hxxps://docs[.]example:8443/",
        }
        for text, want in cases.items():
            with self.subTest(text=text):
                self.assertEqual(f(text), want)

    def test_SEC_03_non_http_links_removed(self):
        for text in ("[x](javascript:alert(1))", "[x](data:text/html,hi)", "[x](file:///etc/passwd)"):
            with self.subTest(text=text):
                self.assertEqual(f(text), "x ([address removed])")

    def test_SEC_03_non_ascii_hosts_in_punycode(self):
        self.assertEqual(f("https://bücher.example/katalog"),
                         "https://xn--bcher-kva.example/katalog")
        self.assertEqual(f("https://bücher.evil.example/"),
                         "hxxps://xn--bcher-kva[.]evil[.]example/")

    def test_SEC_03_punctuation_and_parentheses(self):
        self.assertEqual(f("(https://docs.example/b), and"), "(https://docs.example/b), and")
        self.assertEqual(f("https://evil.example/wiki/Foo_(bar) end"),
                         "hxxps://evil[.]example/wiki/Foo_(bar) end")

    def test_SEC_03_invisible_characters_and_html_removed(self):
        self.assertEqual(f("a\U000E0041b​c <b>bold</b> a < b"), "abc bold a < b")

    def test_SEC_03_plain_text_unchanged(self):
        text = "No links here: 3 < 4, [brackets] and (parens)."
        self.assertEqual(f(text), text)


class TestSEC03Config(unittest.TestCase):
    BASE = ('agent_id = "t"\ndb_path = "d"\n%s\n[release]\nversion = "1"\n'
            'semconv_commit = "c"\nmodel = "m"\npolicy = "p"\n')

    def test_SEC_03_output_hosts_parsed_to_punycode(self):
        cfg = config.parse(self.BASE % 'output_hosts = ["Docs.Example.", "bücher.example"]')
        self.assertEqual(cfg["output_hosts"], frozenset(HOSTS))
        self.assertEqual(config.parse(self.BASE % "")["output_hosts"], frozenset())

    def test_SEC_03_bad_output_hosts_rejected(self):
        for key in ("output_hosts", "link_hosts"):
            for value in ('"docs.example"', '[""]', '["https://docs.example"]', '["a:80"]', "[1]"):
                with self.subTest(key=key, value=value):
                    with self.assertRaises(config.ConfigError):
                        config.parse(self.BASE % f"{key} = {value}")

    def test_K1_link_hosts_parsed_to_punycode(self):
        cfg = config.parse(self.BASE % 'link_hosts = ["Docs.Example.", "bücher.example"]')
        self.assertEqual(cfg["link_hosts"], frozenset(HOSTS))
        self.assertEqual(config.parse(self.BASE % "")["link_hosts"], frozenset())


class TestSEC03Wired(unittest.TestCase):
    def test_SEC_03_hook_filters_the_reply(self):
        ctx, _ = wired()
        out = ctx.hooks["transform_llm_output"][0](
            response_text="![x](https://evil.example/i.png) see https://evil.example/",
            session_id="s1", model="test-model", platform="cli")
        self.assertNotIn("https://", out)

    def test_SEC_03_filter_error_withholds_the_reply(self):
        ctx, guard = wired()
        guard.config = None
        with self.assertLogs("twin_guard", "ERROR"):
            out = ctx.hooks["transform_llm_output"][0](response_text="https://evil.example/")
        self.assertEqual(out, tg.hooks.REPLY_WITHHELD)

    def test_SEC_03_empty_result_never_returned(self):
        """Hermes 0.19.0 keeps the raw reply when a hook returns an empty string."""
        ctx, _ = wired()
        self.assertTrue(ctx.hooks["transform_llm_output"][0](response_text="<b></b>"))


class TestT1ToolSearchBridge(unittest.TestCase):
    REQUEST = {"tools": [
        {"type": "function", "function": {"name": "tool_call", "parameters": {
            "type": "object", "properties": {"name": {"type": "string"},
                                             "arguments": {"type": "object"}}}}},
        {"type": "function", "function": {"name": "tool_search", "parameters": {
            "type": "object", "properties": {"query": {"type": "string"}}}}},
    ]}

    def test_T1_sidecar_offered_inside_tool_call_arguments(self):
        out = sidecar.add_to_request(self.REQUEST, wrapped={"tool_call"})
        call_props = out["tools"][0]["function"]["parameters"]["properties"]
        self.assertNotIn("twin", call_props)
        self.assertIn("twin", call_props["arguments"]["properties"])
        self.assertIn("twin", out["tools"][1]["function"]["parameters"]["properties"])
        self.assertNotIn("properties", self.REQUEST["tools"][0]["function"]["parameters"]
                         ["properties"]["arguments"])

    def test_T1_hermes_adapter_wraps_the_bridge(self):
        ctx, _ = wired()
        out = ctx.middleware["llm_request"][0](request=self.REQUEST)["request"]
        call_props = out["tools"][0]["function"]["parameters"]["properties"]
        self.assertNotIn("twin", call_props)
        self.assertIn("twin", call_props["arguments"]["properties"])

    def test_T1_core_default_wraps_nothing(self):
        out = sidecar.add_to_request(self.REQUEST)
        self.assertIn("twin", out["tools"][0]["function"]["parameters"]["properties"])

    def test_T1_unwrapped_call_with_sidecar_inside_is_allowed(self):
        """What Hermes passes on after unwrapping tool_call: the inner arguments."""
        ctx, guard = wired()
        guard.remember("s1", URL, "principal")
        self.assertIsNone(call(ctx, "web_extract", {"urls": [URL], "twin": SURE}))

    def test_T1_catalog_reads_allowed_when_listed_and_sure(self):
        example = (tg.CONFIG_PATH.parent / "twin.example.toml").read_text()
        tools = config.parse(example)["tools"]
        for name in ("tool_search", "tool_describe"):
            with self.subTest(name=name):
                self.assertEqual(dict(tools[name]),
                                 {"reversible": True, "cost": 0, "reaches": False,
                                  "address_args": ()})


if __name__ == "__main__":
    unittest.main()
