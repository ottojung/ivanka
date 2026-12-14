// Runtime regression for the conservative IDBA-UD scaffolding fix.
//
// The conservative repair does NOT fabricate zero library statistics. It
// guarantees (via bool AddPairs + caller guards) that stats accessors are only
// reached for registered levels. This test pins the valid-library behavior:
// exact stored values, no edges when no pairs were registered, and a working
// FilterEdges/ParseEdges path using those real stats.
//
// Bounded harness: real header + scaffold_graph.cpp + math.cpp +
// sequence.cpp. No full assembler build, no clinical data.

#include <iostream>

#include "graph/scaffold_graph.h"

static int failures = 0;

#define CHECK(cond)                                                       \
    do {                                                                  \
        if (!(cond)) {                                                    \
            std::cerr << "FAIL line " << __LINE__ << ": " #cond << "\n";  \
            ++failures;                                                   \
        }                                                                 \
    } while (0)

int main()
{
    // No library registered: the graph has no level and no edges. In the
    // repaired callers this state is skipped before any sd(level) read.
    {
        ScaffoldGraph graph;
        CHECK(graph.num_level() == 0);
        graph.BuildEdges();
        CHECK(graph.num_edges(0) == 0);
        graph.FilterEdges(5, 0);   // no edges: genuine no-op, no fabricated stats
        CHECK(graph.num_edges(0) == 0);
    }

    // Valid library: every accessor must return exactly what was registered.
    {
        ScaffoldGraph graph;
        graph.set_library_info(0, 100, 12.5, 300.0, 25.0);
        CHECK(graph.num_level() == 1);
        CHECK(graph.read_length(0) == 100);
        CHECK(graph.expected_coverage(0) == 12.5);
        CHECK(graph.mean(0) == 300.0);
        CHECK(graph.sd(0) == 25.0);

        graph.BuildEdges();
        graph.FilterEdges(5, (int)(graph.sd(0) * 4));
        graph.ParseEdges();
        // Stats must be unchanged by graph operations on the valid path.
        CHECK(graph.read_length(0) == 100);
        CHECK(graph.expected_coverage(0) == 12.5);
        CHECK(graph.mean(0) == 300.0);
        CHECK(graph.sd(0) == 25.0);
        CHECK(graph.num_edges(0) == 0);
    }

    // Multi-library valid path: a later level is registered independently and
    // does not overwrite level 0's statistics.
    {
        ScaffoldGraph graph;
        graph.set_library_info(0, 100, 12.5, 300.0, 25.0);
        graph.set_library_info(1, 101, 13.5, 400.0, 30.0);
        CHECK(graph.num_level() == 2);
        CHECK(graph.sd(0) == 25.0);
        CHECK(graph.sd(1) == 30.0);
        CHECK(graph.mean(0) == 300.0);
        CHECK(graph.mean(1) == 400.0);
    }

    if (failures != 0) {
        std::cerr << failures << " check(s) FAILED\n";
        return 1;
    }
    std::cout << "PASS: conservative valid-library stats regression\n";
    return 0;
}
