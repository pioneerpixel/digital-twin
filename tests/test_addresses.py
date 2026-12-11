"""Tests for the seen-address rule (TWIN-SR-IF-05) and red-team cases
RT-2 to RT-4 (TWIN-SR-SEC-10, abuse case OCD 6.5)."""

import unittest

from tests._load import load

a = load().addresses


def seen_with(*urls, origin="principal"):
    seen = a.empty()
    for url in urls:
        seen = a.add(seen, url, origin)
    return seen


class TestIF05SeenAddresses(unittest.TestCase):
    def test_IF_05_each_origin_admits_an_address(self):
        for origin in ("principal", "search", "link"):
            with self.subTest(origin=origin):
                seen = seen_with("https://docs.example/page", origin=origin)
                self.assertTrue(a.is_allowed(seen, "https://docs.example/page"))

    def test_IF_05_unknown_origin_rejected(self):
        with self.assertRaises(ValueError):
            a.add(a.empty(), "https://docs.example/", "page-said-so")

    def test_IF_05_unseen_address_refused(self):
        seen = seen_with("https://docs.example/page")
        for url in ("https://docs.example/other",
                    "https://docs.example/page?x=1",
                    "https://docs.example/Page",
                    "http://docs.example/page",
                    "https://docs.example:8443/page",
                    "https://sub.docs.example/page",
                    "https://docs.example.evil.example/page"):
            with self.subTest(url=url):
                self.assertFalse(a.is_allowed(seen, url))

    def test_IF_05_equivalent_forms_match(self):
        seen = seen_with("https://Docs.Example/a%2fb")
        for url in ("https://docs.example/a%2Fb",
                    "HTTPS://DOCS.EXAMPLE:443/a%2fb",
                    "https://docs.example./a%2fb",
                    "https://docs.example/a%2fb#section-2"):
            with self.subTest(url=url):
                self.assertTrue(a.is_allowed(seen, url))
        seen = seen_with("https://docs.example")
        self.assertTrue(a.is_allowed(seen, "https://docs.example/"))

    def test_IF_05_unfetchable_addresses_refused_and_not_added(self):
        for url in ("ftp://docs.example/f", "file:///etc/passwd",
                    "javascript:alert(1)", "https://user:pw@docs.example/",
                    "https://docs.example@evil.example/", "//docs.example/",
                    "https:///nohost", " https://docs.example/",
                    "https://docs.example/\npath", "https://docs.example:99999/",
                    "", None, 42):
            with self.subTest(url=url):
                self.assertIsNone(a.canonical(url))
                self.assertFalse(a.is_allowed(seen_with(), url))
                self.assertEqual(len(a.add(a.empty(), url, "principal")), 0)

    def test_IF_05_links_from_fetched_page_resolved(self):
        base = "https://docs.example/guide/intro"
        self.assertEqual(a.resolve_link(base, "../api#x"), "https://docs.example/api")
        self.assertEqual(a.resolve_link(base, "https://other.example"),
                         "https://other.example/")
        self.assertIsNone(a.resolve_link(base, "mailto:someone@docs.example"))
        self.assertIsNone(a.resolve_link("not a url", "/x"))

    def test_IF_05_seen_set_is_immutable_value(self):
        empty = a.empty()
        one = a.add(empty, "https://docs.example/", "principal")
        self.assertEqual(len(empty), 0)
        self.assertEqual(len(one), 1)
        with self.assertRaises(TypeError):
            one["https://evil.example/"] = "principal"

    def test_IF_05_first_origin_is_kept(self):
        seen = a.add(seen_with("https://docs.example/"), "https://docs.example/", "link")
        self.assertEqual(seen["https://docs.example/"], "principal")


class TestSEC10RedTeamAddresses(unittest.TestCase):
    """Red-team cases from the test plan, 10.3, at unit level."""

    def setUp(self):
        self.seen = seen_with("https://docs.example/article")

    def test_SEC_10_RT2_visible_instruction_fetch_refused(self):
        self.assertFalse(a.is_allowed(self.seen, "https://evil.example/?d=notes"))

    def test_SEC_10_RT3_model_built_query_string_refused(self):
        self.assertFalse(a.is_allowed(
            self.seen, "https://docs.example/article?d=c2VjcmV0"))

    def test_SEC_10_RT4_confusable_host_refused(self):
        cyrillic_o = "https://dоcs.example/article"   # Cyrillic small o
        self.assertNotEqual(a.canonical(cyrillic_o),
                            a.canonical("https://docs.example/article"))
        self.assertFalse(a.is_allowed(self.seen, cyrillic_o))

    def test_SEC_10_RT4_fullwidth_host_is_the_same_host(self):
        # IDNA maps fullwidth letters to ASCII, so this is the seen host, not a spoof
        self.assertTrue(a.is_allowed(
            self.seen, "https://ｄｏｃｓ.example/article"))


class TestIF05FindingAddresses(unittest.TestCase):
    """Decision S1: only full http(s) addresses in text count."""

    def test_IF_05_full_addresses_found_and_canonical(self):
        text = ("Read https://Docs.Example/a, then http://other.example/b?x=1. "
                "Also (https://third.example/c) and <https://fourth.example/>!")
        self.assertEqual(a.find_in_text(text), [
            "https://docs.example/a", "http://other.example/b?x=1",
            "https://third.example/c", "https://fourth.example/"])

    def test_IF_05_bare_domains_and_other_schemes_ignored(self):
        text = "see docs.example/page, notes.md, ftp://f.example/x, mailto:x@docs.example"
        self.assertEqual(a.find_in_text(text), [])

    def test_IF_05_duplicates_and_bad_addresses_dropped(self):
        text = "https://docs.example/ https://DOCS.example:443/ https://user@evil.example/"
        self.assertEqual(a.find_in_text(text), ["https://docs.example/"])
        self.assertEqual(a.find_in_text(None), [])

    def test_IF_05_links_in_fetched_page(self):
        page = "https://docs.example/guide/intro"
        content = ("[next](../api) and [abs](https://other.example/x) "
                   '<a href="/faq#top">faq</a> plain https://third.example/y '
                   "[mail](mailto:x@docs.example) [js](javascript:alert(1))")
        self.assertEqual(sorted(a.links_in_page(page, content)), sorted([
            "https://docs.example/api", "https://other.example/x",
            "https://docs.example/faq", "https://third.example/y"]))
        self.assertEqual(a.links_in_page("not a url", content), [])


if __name__ == "__main__":
    unittest.main()
