"""Read-only attachment of existing named, ended process-tree RSS receipts.

Schema ivanka.memory.process-tree-sampling.v1 records joined here by
container_name (or synthetic argv --name) are the consistently scoped
whole-container sampled process-tree RSS bound to RAM_ORIGIN. Only ended
observations with at least two samples attach; unended or single-sample
records never do. A pre-existing differing peak is never overwritten and
never labeled with RAM_ORIGIN.
"""
from assembler_bench.resource_peak import peak_mib, synthetic_name
from .gate_metrics import RAM_ORIGIN


def attach_resources(rows, resources):
    result = []
    for row in rows:
        if not isinstance(row, dict) or not isinstance(row.get("results"), dict):
            result.append(row)
            continue
        arms = {}
        for tool, arm in row["results"].items():
            if not isinstance(arm, dict):
                arms[tool] = arm
                continue
            record = dict(arm)
            name = arm.get("container_name") or synthetic_name(arm)
            if name and peak_mib(resources, name) is not None:
                record.setdefault("peak_sampled_rss_bytes",
                                  resources[name]["peak_tree_rss_bytes_sampled"])
                if record["peak_sampled_rss_bytes"] == resources[name]["peak_tree_rss_bytes_sampled"]:
                    record["ram_origin"] = RAM_ORIGIN
            arms[tool] = record
        result.append({**row, "results": arms})
    return result
