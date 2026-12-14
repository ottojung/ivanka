#!/usr/bin/env python3
"""Source-level regression invariants for the IDBA-UD invalid-insert repair.

Upstream a1bafe6b: ``AddPairs`` returns early when ``EstimateDistance`` yields
an invalid insert distance, before ``set_library_info`` registers any stats.
``Scaffold`` then unconditionally evaluates ``scaffold_graph.sd(level)`` for
every read level, indexing an empty ``std::vector<double>`` (SIGSEGV at
``src/release/idba_ud.cpp:526``).

This test reads source only: no build, no network, no live-registry mutation.
Usage: python3 test_source_invariants.py [IDBA_SOURCE_ROOT]
"""
from pathlib import Path
import sys

ROOT = (Path(sys.argv[1]).resolve() if len(sys.argv) > 1
        else Path(__file__).resolve().parents[1])
UD = ROOT / "src/release/idba_ud.cpp"
GRAPH = ROOT / "src/graph/scaffold_graph.h"

failures = []


def require(cond, label):
    if not cond:
        failures.append(label)


text = UD.read_text()
graph = GRAPH.read_text()

# AddPairs reports whether it registered a library for this level.
require("bool AddPairs(" in text, "AddPairs must return bool")
require("return false;" in text, "invalid estimate must return false")
require("return true;" in text, "valid estimate must return true")

# The only set_library_info call must precede the true return.
set_i = text.find("set_library_info(level, read_length, mean_coverage, median, sd);")
true_i = text.rfind("return true;")
require(0 <= set_i < true_i, "set_library_info must precede return true")

# No fabricated zero library info may be introduced.
require("set_library_info(level, 0" not in text,
        "fabricated zero library info is not allowed")

# The raw accessors must remain untouched (no zero-default masking).
require("double sd(int level) const { return sd_[level]; }" in graph,
        "scaffold_graph.h: sd() must remain unmodified (no fabricated stats)")

# Scaffold must track validity and skip an unregistered level before any read.
require("vector<bool> valid_library(read_files.size(), false);" in text,
        "missing validity tracking")
require("valid_library[level] = AddPairs(" in text,
        "validity must come from AddPairs return value")
loop_i = text.find(
    "for (int level = 0; level < (int)read_files.size(); ++level)\n"
    "    {\n        if (!valid_library[level])")
require(loop_i >= 0, "stats loop must skip unregistered level first")
sd_i = text.find("scaffold_graph.sd(level) * 4")
require(sd_i > loop_i >= 0, "sd(level) must occur after the skip guard")
require(text.count("valid_library[level] = AddPairs(") == 1,
        "expected exactly one AddPairs call")

# No AddPair call may exist on the invalid branch.
false_i = text.find("return false;")
add_i = text.find("scaffold_graph.AddPair(", false_i)
require(false_i < add_i < true_i,
        "AddPair calls must be between false and true returns")

if failures:
    for failure in failures:
        print("FAIL:", failure)
    sys.exit(1)
print("PASS: IDBA-UD invalid-insert source invariants")
