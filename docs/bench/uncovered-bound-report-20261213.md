# Uncovered bound report (diagnostic-only)

`benchmarks/uncovered_report.py` is the reporting companion for the
uncovered alignment rule. It reports why a sample is flagged; it never
decides anything. No score, threshold, gate, admission rule, MiCall
configuration, RAM rule or receipt is read or changed by it, and no
qualification campaign is part of this tool.

## Why the report splits the rule

The uncovered sample rule has two independent disjuncts:

- below 90% of the best successful rival (`below_90`);
- below the worst successful rival (`below_worst`).

The uncovered score uses the final MiCall MAX consensus at minimum depth 1,
while the covered score uses the same final output at the clinical depth
100. A depth-1-only difference can therefore come from low-depth consensus
extension, a reference hop, or the maximum over many fragments. The report
keeps the two disjuncts apart and labels each one by its own depth-100
behaviour:

| label | meaning |
|---|---|
| `depth_extension_suspect` | the disjunct fires at depth 1 and clears at depth 100 |
| `below_90_persistent` / `below_worst_persistent` | the same disjunct still fires at depth 100 |
| `below_90_undetermined` / `below_worst_undetermined` | a depth-1 rival has no depth-100 arm, so P3 missingness leaves it unresolved, never cleared |
| `below_worst_depth1_only` | the below-worst disjunct fires at depth 1 and clears at depth 100 |

A case that is persistent in one disjunct but not the other is labelled per
disjunct, not per case. The below-worst disjunct is reported as its own
stable view rather than being dismissed as extension.

## Same-target and support views

- The same-target view applies the production rule again after restricting
  the rivals to those whose reference equals the candidate's reference. It
  is reported next to the all-reference view, never instead of it.
- The support view reports exact-coverage supported-base and distinct-key
  deficits against each rival that has a support observation. Its
  denominator is the number of the six weight tools with a published
  covered arm: a tool's unmapped fraction U exists exactly when that arm is
  published. The report never turns a support deficit into a gate, and it
  does not promote M2, M4, M5 or S_frac.

## Input and output

The CLI consumes a JSON document and writes `cases.csv`, `summary.json` and
`report.md`:

```sh
python -m benchmarks.uncovered_report --input cases.json --out report
```

```json
{
  "generation": "physical registry <image> <UTC date>",
  "cases": [
    {
      "id": "R001",
      "candidate": {"score": 100, "reference": "HIV1-CON",
                     "support": {"supported_bases": 90, "distinct_keys": 80}},
      "rivals": {"iva": {"score": 95, "reference": "HIV1-CON",
                          "support": {"supported_bases": 95, "distinct_keys": 82}}},
      "candidate_covered": {"score": 100},
      "rivals_covered": {"iva": {"score": 95}}
    }
  ]
}
```

`generation` is mandatory: a report that does not name the candidate
generation is refused by `summarize`. `id`, `candidate`, `rivals`,
`candidate_covered` and `rivals_covered` are required per case; `multi`,
`competitors` and the arm `reference`/`support` fields are optional. Arms are
successful observations only - a failed or missing arm is absent, and an
absent depth-100 rival is what produces `undetermined`.

## Tests

`benchmarks/test_uncovered_report.py` covers each label with small
deterministic fixtures: cleared below-90, persistent below-90, stable
below-worst, depth-1-only below-worst, both disjuncts, a missing depth-100
rival, the same-target restriction, an absent same-target comparison, the U
denominator and support deficits, a passing case, and the mandatory
generation label.
