"""Render an existing work-graph query as DOT, without querying or scheduling."""
import argparse
import json
from pathlib import Path
import sys


def quote(value):
    return json.dumps(value, ensure_ascii=False)


def render(report, selected=()):
    results = report["results"]
    nodes = results["nodes"]
    chosen = set(selected)
    if chosen - nodes.keys():
        raise ValueError("selected work must name existing graph nodes")
    provenance = report.get("provenance", {})
    selection = provenance.get("candidate_selection", {})
    status = []
    if report.get("evidence_authentication") != "signed_public_snapshot_and_shared_private_records":
        status.append("Evidence not authenticated — not release proof")
    if provenance.get("errors"):
        status.append("Provenance errors — do not treat as verified")
    if selection.get("target_provisional"):
        status.append("Provisional target")
    if selection.get("inspection_only"):
        status.append("Inspection only")
    title = ["Ivanka work graph",
             "Snapshot: " + (provenance.get("snapshot") or "not supplied"),
             "Candidate: " + (provenance.get("identity") or "not supplied"),
             "Main: " + (provenance.get("main_head") or "not supplied"),
             "Recorded query, not a live scheduling authority",
             *status]
    lines = [
        "digraph work {",
        '  graph [rankdir=LR, bgcolor="white", pad=0.3, labelloc=t, labeljust=l,'
        ' fontname="sans-serif", nodesep=0.25, ranksep=0.75];',
        '  node [shape=box, style="rounded,filled", fontname="sans-serif",'
        ' fontcolor="#172536", margin="0.14,0.09"];',
        '  edge [color="#718096", arrowsize=0.7];',
        "  label=" + quote("\n".join(title)) + ";",
    ]
    palette = {"Completed": "#e4f4e9", "Ready": "#fff3d1", "Blocked": "#edf0f4"}
    for name, node in nodes.items():
        state = "Completed" if node["done"] else "Ready" if node["ready"] else "Blocked"
        highlighted = name in chosen
        label = name + "\n" + state + (" · selected work" if highlighted else "")
        lines.append(f"  {quote(name)} [label={quote(label)}, fillcolor={quote(palette[state])},"
                     f' color="{("#2768be" if highlighted else "#697586")}",'
                     f" penwidth={2.5 if highlighted else 1.0}];")
    for name, node in nodes.items():
        for key, style in (("depends_on", "solid"), ("work_requires", "dashed")):
            for dependency in node[key]:
                if dependency not in nodes:
                    raise ValueError(f"unknown graph prerequisite: {dependency}")
                lines.append(f"  {quote(dependency)} -> {quote(name)} [style={style}];")
    lines.append('  subgraph cluster_legend { label="Solid: completion dependency; dashed: launch prerequisite";'
                 ' color="#d7dce3"; fontsize=10;'
                 ' legend [label="Blue outline: work selected, not proof of completion",'
                 ' shape=plaintext, style="", color="#2768be"]; }')
    return "\n".join([*lines, "}", ""])


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("query", type=Path, help="saved qualification CLI JSON")
    parser.add_argument("--selected", action="append", default=[], metavar="NODE")
    args = parser.parse_args(argv)
    try:
        report = json.loads(args.query.read_text())
        sys.stdout.write(render(report, args.selected))
    except (KeyError, TypeError, ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
