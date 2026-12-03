import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tests.module_suite import build_suite, suite_for


class ModuleSuiteTests(unittest.TestCase):
    def test_select_an_independent_module(self):
        # No grid, ticks, Pygame, or boolean signals in this module.
        with tempfile.TemporaryDirectory(dir=".") as root:
            module = Path(root, "moduls", "sample_text")
            module.mkdir(parents=True)
            (module / "contracts.py").write_text(
                "def block_ids(): return ['uppercase']\n"
                "def check(key): assert 'abc'.upper() == 'ABC'\n"
                "CHECKS = {'uppercase': check}\n"
            )
            with patch.object(sys, "path", [root, *sys.path]):
                result = unittest.TestResult()
                suite_for(["sample_text"]).run(result)
            self.addCleanup(sys.modules.pop, "moduls.sample_text.contracts", None)
            self.addCleanup(sys.modules.pop, "moduls.sample_text", None)
            self.assertEqual(result.testsRun, 1)
            self.assertTrue(result.wasSuccessful(), (result.errors, result.failures))

    def test_reports_missing_unknown_and_broken_checks(self):
        def broken(key):
            raise AssertionError("incorrect output")

        provider = SimpleNamespace(__name__="sample", block_ids=lambda: {"new", "broken"},
                                   CHECKS={"removed": lambda key: None, "broken": broken})
        result = unittest.TestResult()
        with self.assertWarnsRegex(UserWarning, "missing tests .*new.*unknown blocks .*removed"):
            build_suite(provider).run(result)
        self.assertEqual(len(result.failures), 1)
        self.assertIn("incorrect output", result.failures[0][1])
