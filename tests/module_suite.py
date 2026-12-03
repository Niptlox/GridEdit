"""Build standard unittest suites from each module's behavioral contract."""
import argparse
import importlib
import unittest
from pathlib import Path


def build_suite(provider):
    checks = provider.CHECKS
    inventory = set(provider.block_ids())

    def check_inventory():
        if not inventory or inventory != set(checks):
            missing = sorted(inventory - checks.keys())
            unknown = sorted(checks.keys() - inventory)
            raise AssertionError(f"Inventory size {len(inventory)}, missing tests {missing}, unknown blocks {unknown}")

    name = provider.__name__
    suite = unittest.TestSuite()
    suite.addTest(unittest.FunctionTestCase(check_inventory, description=f"{name}: inventory"))
    for block, check in checks.items():
        def run_check(block=block, check=check):
            check(block)

        suite.addTest(unittest.FunctionTestCase(run_check, description=f"{name}: {block}"))
    # Modules may also export ordinary TestCase classes for multi-block regressions.
    suite.addTests(unittest.defaultTestLoader.loadTestsFromModule(provider))
    return suite


def module_names():
    root = Path(__file__).resolve().parents[1] / "moduls"
    return sorted(p.name for p in root.iterdir()
                  if (p / "tileset.res").is_file() or (p / "contracts.py").is_file())


def suite_for(names):
    if not names:
        raise ValueError("No GridEdit modules found")
    suite = unittest.TestSuite()
    for name in names:
        provider = importlib.import_module(f"moduls.{name}.contracts")
        suite.addTests(build_suite(provider))
    return suite


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("modules", nargs="*", help="directories under moduls/ (default: all)")
    args = parser.parse_args()
    result = unittest.TextTestRunner(verbosity=2, buffer=True).run(suite_for(args.modules or module_names()))
    raise SystemExit(0 if result.wasSuccessful() else 1)
