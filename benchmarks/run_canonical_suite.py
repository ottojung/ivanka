"""Run the canonical Python suite with exact, test-scoped memoization.

The suite drives the pinned likelihood oracle through many overlapping
placements.  ``read_metrics_oracle.emission`` is a pure function of its three
string arguments, so identical arguments always produce the identical float;
remembering those values removes repeated work without changing any computed
value, assertion or test.  The memo lives only in this test process: production
code and the pinned scientific implementation identity are untouched.
"""
import sys
import unittest
from functools import lru_cache

from benchmarks import read_metrics_oracle


def install_emission_memo():
    """Memoize the pure oracle emission for this process, once."""
    if getattr(read_metrics_oracle.emission, "cache_info", None) is not None:
        return read_metrics_oracle.emission
    read_metrics_oracle.emission = lru_cache(maxsize=None)(read_metrics_oracle.emission)
    return read_metrics_oracle.emission


def main():
    install_emission_memo()
    loader = unittest.TestLoader()
    suite = loader.discover("benchmarks", pattern="test_*.py")
    result = unittest.TextTestRunner(verbosity=1).run(suite)
    return 0 if result.wasSuccessful() else 1


if __name__ == "__main__":
    sys.exit(main())
