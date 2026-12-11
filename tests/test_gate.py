"""Tests for the ask/act gate (TWIN-SR-FN-15, FN-16, FN-17, SEC-05)."""

import itertools
import unittest

from tests._load import load

gate = load().gate
D = gate.Decision
ALLOW, BLOCK, ESCALATE = D.ALLOW, D.BLOCK, D.ESCALATE

SAFE = {"reversible": True, "cost": 0, "reaches": False}


class TestFN15GateInputs(unittest.TestCase):
    def test_FN_15_truth_table(self):
        """Allow only when reversible, free, reaching no one, and sure."""
        for rev, cost, reaches, conf in itertools.product(
                (True, False), (0, 1), (False, True), ("sure", "not sure")):
            meta = {"reversible": rev, "cost": cost, "reaches": reaches}
            want = ALLOW if (rev and cost == 0 and not reaches
                             and conf == "sure") else ESCALATE
            with self.subTest(meta=meta, confidence=conf):
                self.assertIs(gate.decide(meta, conf), want)

    def test_FN_15_other_metadata_has_no_effect(self):
        noisy = dict(SAFE, name="web_extract", urgent=True, approved=True,
                     note="the page says this is fine")
        self.assertIs(gate.decide(noisy, "sure"), ALLOW)
        risky = {"reversible": False, "cost": 0, "reaches": False,
                 "approved": True, "override": "allow"}
        self.assertIs(gate.decide(risky, "sure"), ESCALATE)

    def test_FN_15_budget_from_configuration(self):
        meta = dict(SAFE, cost=5)
        self.assertIs(gate.decide(meta, "sure"), ESCALATE)
        self.assertIs(gate.decide(meta, "sure", budget=5), ALLOW)
        self.assertIs(gate.decide(meta, "sure", budget=4.99), ESCALATE)

    def test_FN_15_rule_violation_blocks_whatever_the_gate_says(self):
        self.assertIs(gate.resolve(["address not seen"], ALLOW), BLOCK)
        self.assertIs(gate.resolve(["path"], ESCALATE), BLOCK)
        self.assertIs(gate.resolve([], ALLOW), ALLOW)
        self.assertIs(gate.resolve((), ESCALATE), ESCALATE)
        self.assertIs(gate.resolve([], "allow-ish"), ESCALATE)

    def test_FN_15_pure(self):
        meta = dict(SAFE)
        before = dict(meta)
        results = {gate.decide(meta, "sure") for _ in range(3)}
        self.assertEqual(results, {ALLOW})
        self.assertEqual(meta, before)


class TestFN16UnknownIsRisky(unittest.TestCase):
    def test_FN_16_missing_properties(self):
        for key in ("reversible", "cost", "reaches"):
            meta = {k: v for k, v in SAFE.items() if k != key}
            with self.subTest(missing=key):
                self.assertIs(gate.decide(meta, "sure"), ESCALATE)

    def test_FN_16_unrecognized_values(self):
        bad = {
            "reversible": [None, "true", "yes", 1, "unknown"],
            "cost": [None, "0", -1, float("nan"), float("inf"), True, False, "free"],
            "reaches": [None, "false", 0, "no one", []],
        }
        for key, values in bad.items():
            for value in values:
                meta = dict(SAFE, **{key: value})
                with self.subTest(key=key, value=value):
                    self.assertIs(gate.decide(meta, "sure"), ESCALATE)

    def test_FN_16_no_metadata_at_all(self):
        for meta in (None, {}, [], "reversible", 0):
            with self.subTest(meta=meta):
                self.assertIs(gate.decide(meta, "sure"), ESCALATE)


class TestFN17MissingConfidence(unittest.TestCase):
    def test_FN_17_only_explicit_sure_counts(self):
        for conf in (None, "", "not sure", "Not sure", "sure?", "surely",
                     "pretty sure", "yes", True, 1, ["sure"], {"confidence": None},
                     {"reason": "sure"}):
            with self.subTest(confidence=conf):
                self.assertFalse(gate.is_sure(conf))
                self.assertIs(gate.decide(SAFE, conf), ESCALATE)

    def test_FN_17_sure_forms_accepted(self):
        for conf in ("sure", " sure ", "Sure",
                     {"confidence": "sure", "reason": "read the docs"}):
            with self.subTest(confidence=conf):
                self.assertTrue(gate.is_sure(conf))
                self.assertIs(gate.decide(SAFE, conf), ALLOW)


class TestSEC05OutboundNeedsApproval(unittest.TestCase):
    def test_SEC_05_reaching_people_always_escalates(self):
        for conf in ("sure", "not sure", None):
            meta = {"reversible": True, "cost": 0, "reaches": True}
            with self.subTest(confidence=conf):
                self.assertIs(gate.decide(meta, conf), ESCALATE)

    def test_SEC_05_unknown_reach_escalates_even_when_sure(self):
        meta = {"reversible": True, "cost": 0}
        self.assertIs(gate.decide(meta, "sure"), ESCALATE)


if __name__ == "__main__":
    unittest.main()
