"""Include installed module contracts in standard unittest discovery."""
from tests.module_suite import module_names, suite_for


def load_tests(loader, tests, pattern):
    return suite_for(module_names())
