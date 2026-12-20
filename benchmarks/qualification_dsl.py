"""Private qualification algebra on a prevalidated, version-consistent panel.

Not an evidence authenticator: callers must verify receipts, metric versions,
sample admission and exact candidate/comparator identity before evaluation.
"""
from collections import Counter
from dataclasses import dataclass
from decimal import Decimal
from enum import Enum
from fractions import Fraction
from typing import Callable

from benchmarks.assembler_bench.exact_psi import exact_grouped

REVISION = "qualification-algebra-v3"
CANDIDATE = "ivanka"
RIVALS = ("iva", "abyss", "haploflow", "megahit", "spades", "velvet")
ROSTER = (CANDIDATE, *RIVALS)
Number = Fraction | None


class Scope(Enum):
    ALL = "all"
    PHYSICAL = "physical"
    SYNTHETIC = "synthetic"


All, Physical, Synthetic = Scope.ALL, Scope.PHYSICAL, Scope.SYNTHETIC


def rational(value):
    """Exact input decimal semantics; reject booleans and nonfinite values."""
    if type(value) not in (int, float, str, Fraction, Decimal):
        raise ValueError("expected a finite number")
    return Fraction(str(value))


def exact_fraction_text(value):
    """Render an exact aggregate without Python's integer string digit limit."""
    # Decimal construction from an integer is exact and independent of the
    # decimal context precision. Keep the existing Fraction text format.
    numerator = str(Decimal(value.numerator))
    return (numerator if value.denominator == 1
            else numerator + "/" + str(Decimal(value.denominator)))


def exact_fraction_from_text(value):
    """Read the canonical text emitted by exact_fraction_text, losslessly."""
    numerator, sep, denominator = value.partition("/")
    result = Fraction(Decimal(numerator))
    if sep:
        result /= Fraction(Decimal(denominator))
    return result


@dataclass(frozen=True)
class Row:
    id: str
    scope: Scope
    arms: dict

    def success(self, tool):
        return self.arms.get(tool, {}).get("status") == "success"

    def value(self, key, tool):
        if not self.success(tool):
            return None
        return self.arms[tool].get("metrics", {}).get(key)

    @property
    def candidate_failed(self):
        return (self.arms.get(CANDIDATE, {}).get("status") == "failed"
                and any(self.success(tool) for tool in RIVALS))

    @property
    def weight(self):
        observed = [self.value("unmapped_to_covered_fraction", tool)
                    for tool in RIVALS if self.success(tool)]
        if not observed or any(x is None for x in observed):
            return None
        return 1 - min(observed)


FRACTION_KEYS = {"unmapped_to_covered_fraction", "exact_coverage",
                 "kmer_precision", "kmer_recall"}
RESOURCE_KEYS = {"peak_ram", "retired_instructions"}
METRIC_KEYS = FRACTION_KEYS | RESOURCE_KEYS | {
    "covered_alignment", "hybrid_alignment", "likelihood", "continuity",
    "soft_clip_count",
}


def _parse_arms(arms):
    if not isinstance(arms, dict) or not set(arms) <= set(ROSTER):
        raise ValueError("invalid arm roster")
    result = {}
    for tool, arm in arms.items():
        if not isinstance(arm, dict) or arm.get("status") not in (
                "success", "failed", "missing"):
            raise ValueError("invalid execution status")
        metrics = arm.get("metrics", {})
        if not isinstance(metrics, dict) or not set(metrics) <= METRIC_KEYS:
            raise ValueError("unknown or invalid metric")
        parsed = {}
        for key, value in metrics.items():
            if value is None:
                continue
            try:
                number = rational(value)
            except (ValueError, ArithmeticError) as exc:
                raise ValueError(f"invalid {tool}:{key}") from exc
            if (number < 0 or (key in FRACTION_KEYS and number > 1)
                    or (key in RESOURCE_KEYS
                        and (number <= 0 or number.denominator != 1))):
                raise ValueError(f"out-of-domain {tool}:{key}")
            parsed[key] = number
        result[tool] = {"status": arm["status"], "metrics": parsed}
    return result


@dataclass(frozen=True)
class Panel:
    rows: tuple[Row, ...]

    @classmethod
    def parse(cls, data):
        """An explicit expected manifest prevents omitted rows looking complete."""
        if not isinstance(data, dict):
            raise ValueError("panel must be an object")
        manifest = {}
        for scope in (Physical, Synthetic):
            ids = data.get(scope.value)
            if not isinstance(ids, list):
                raise ValueError("expected sample IDs must be a list")
            for name in ids:
                if not isinstance(name, str) or not name or name in manifest:
                    raise ValueError("duplicate or invalid expected sample ID")
                manifest[name] = scope
        observations = {}
        if not isinstance(data.get("rows"), list):
            raise ValueError("rows must be a list")
        for raw in data["rows"]:
            if not isinstance(raw, dict):
                raise ValueError("invalid sample observation")
            name = raw.get("id")
            if not isinstance(name, str) or name not in manifest or name in observations:
                raise ValueError("unexpected or duplicate sample observation")
            observations[name] = _parse_arms(raw.get("arms"))
        return cls(tuple(Row(name, scope, observations.get(name, {}))
                         for name, scope in manifest.items()))

    def select(self, scope):
        if not isinstance(scope, Scope):
            raise ValueError("invalid sample scope")
        return tuple(row for row in self.rows
                     if scope is All or row.scope is scope)


@dataclass(frozen=True)
class Metric:
    name: str
    direction: int
    value: Callable[[Row, str], Number]
    full_row: bool = False

    def get(self, row, tool):
        return self.value(row, tool)

    def comparable(self, row):
        return all(self.get(row, tool) is not None for tool in ROSTER)


@dataclass(frozen=True)
class Delta:
    name: str
    value: Callable[[Row, str], Number]

    def get(self, row, rival):
        return self.value(row, rival)


def Input(name, *, higher=True, full_row=False):
    if name not in METRIC_KEYS:
        raise ValueError("unknown metric input")
    return Metric(name, 1 if higher else -1,
                  lambda row, tool: row.value(name, tool), full_row)


HYBRID_SCALE = 10000


def MaybeNormalizedAlignmentScore() -> Metric:
    """Known-truth alignment on a 0..1 scale where truth exists, else 0.

    Scored as the sixth QMET advantage (founder decision 2026-12-18).

    Synthetic rows declare their truths, so the value is the existing
    unweighted hybrid alignment (0..10000) divided by 10000. Physical rows
    have no known truth and every successful arm reports exactly 0: a
    declared constant, not a measurement and not "aligned nothing". Derived
    from stored evidence on read; it is never a stored metric, so it adds no
    evidence obligation. A failed or missing arm, or a synthetic arm without
    a hybrid alignment, is unavailable (None), not zero.
    """
    def value(row, tool):
        if not row.success(tool):
            return None
        if row.scope is not Synthetic:
            return Fraction(0)
        score = row.value("hybrid_alignment", tool)
        if score is None:
            return None
        if not 0 <= score <= HYBRID_SCALE:
            raise ValueError(f"hybrid alignment outside 0..{HYBRID_SCALE}: {row.id}:{tool}")
        return score / HYBRID_SCALE
    return Metric("maybe_normalized_alignment_score", 1, value)


def Advantage(metric: Metric) -> Delta:
    def value(row, rival):
        if metric.full_row and not metric.comparable(row):
            return None
        i, a = metric.get(row, CANDIDATE), metric.get(row, rival)
        return None if i is None or a is None else metric.direction * (i - a)
    return Delta(f"Advantage[{metric.name}]", value)


def Normalize(metric: Metric) -> Metric:
    def value(row, tool):
        x = metric.get(row, tool)
        values = [metric.get(row, b) for b in ROSTER]
        observed = [v for v in values if v is not None]
        if x is None or values[0] is None or len(observed) < 2:
            return None
        lo, hi = min(observed), max(observed)
        if lo == hi:
            return Fraction(1)
        return (x - lo if metric.direction == 1 else hi - x) / (hi - lo)
    return Metric(f"Normalize[{metric.name}]", 1, value)


def Efficiency(metric: Metric) -> Metric:
    if metric.direction != -1:
        raise ValueError("Efficiency requires a lower-is-better resource")

    def value(row, tool):
        x = metric.get(row, tool)
        if x is None:
            return None
        if x <= 0:
            raise ValueError("Efficiency requires positive consumption")
        return 1 / x
    return Metric(f"Efficiency[{metric.name}]", 1, value, metric.full_row)


def ByScope(*, physical: Metric, synthetic: Metric) -> Metric:
    """One metric per cohort, for a quantity each cohort measures differently."""
    if physical.direction != synthetic.direction:
        raise ValueError("ByScope needs metrics with one direction")

    def value(row, tool):
        chosen = synthetic if row.scope is Synthetic else physical
        return chosen.get(row, tool)
    return Metric(f"ByScope[{physical.name},{synthetic.name}]", physical.direction, value)


def ScaleByBest(metric: Metric, *, minimum) -> Metric:
    """Legacy common physical alignment scale M, NOT min-max normalization."""
    minimum = rational(minimum)
    if metric.direction != 1 or minimum <= 0:
        raise ValueError("invalid best-score scaling")

    def value(row, tool):
        x = metric.get(row, tool)
        if x is None:
            return None
        observed = [metric.get(row, b) for b in ROSTER]
        return x / max([minimum, *(v for v in observed if v is not None)])
    return Metric(f"ScaleByBest[{metric.name}]", 1, value, metric.full_row)


def _successful(row):
    return [tool for tool in ROSTER if row.success(tool)]


def ShareOfBest(metric: Metric, *, minimum=0, least=0) -> Metric:
    """Each arm's share of the best value on its sample, in (0, 1].

    Higher-is-better: max(x, least) / max(minimum, best). Lower-is-better:
    best / x. A share is unavailable on a sample where the best is not
    positive, so the factor drops out for every arm there (see Product).
    """
    minimum, least = rational(minimum), rational(least)
    if minimum < 0 or least < 0:
        raise ValueError("invalid share of best")

    def value(row, tool):
        x = metric.get(row, tool)
        observed = [v for v in (metric.get(row, b) for b in _successful(row)) if v is not None]
        if x is None or not observed:
            return None
        if metric.direction == 1:
            top = max(minimum, *observed)
            return None if top <= 0 else max(x, least) / top
        low = min(observed)
        return None if low <= 0 or x <= 0 else low / x
    return Metric(f"ShareOfBest[{metric.name}]", 1, value, metric.full_row)


def Unclipped(metric: Metric) -> Metric:
    """Unclipped bases per 1000 mapped bases, from a soft-clip density."""
    if metric.direction != -1:
        raise ValueError("Unclipped needs a lower-is-better clip density")

    def value(row, tool):
        x = metric.get(row, tool)
        if x is None:
            return None
        if not 0 <= x <= 1000:
            raise ValueError(f"soft clips outside 0..1000 per 1000 bases: {row.id}:{tool}")
        return 1000 - x
    return Metric(f"Unclipped[{metric.name}]", 1, value)


def Product(required: Metric, *optional: Metric) -> Metric:
    """required times every optional factor that every successful arm of the
    sample has; a factor missing for any arm is left out for all of them, so
    no sample is excluded by a missing factor (founder decision 2026-12-20)."""
    def value(row, tool):
        x = required.get(row, tool)
        if x is None:
            return None
        arms = _successful(row)
        for factor in optional:
            values = [factor.get(row, b) for b in arms]
            if None not in values:
                x *= factor.get(row, tool)
        return x
    names = ",".join(m.name for m in (required, *optional))
    return Metric(f"Product[{names}]", 1, value, required.full_row)


def PerShare(cost: Metric, share: Metric) -> Metric:
    """Quality-adjusted cost: raw cost divided by the arm's share of the best
    output on the sample (founder decision 2026-12-20)."""
    if cost.direction != -1 or share.direction != 1:
        raise ValueError("PerShare needs a lower-is-better cost and a share")

    def value(row, tool):
        x, q = cost.get(row, tool), share.get(row, tool)
        if x is None or q is None:
            return None
        if not 0 < q <= 1:
            raise ValueError(f"share outside (0, 1]: {row.id}:{tool}")
        return x / q
    return Metric(f"PerShare[{cost.name},{share.name}]", -1, value, cost.full_row)


def Weighted(expr: Metric | Delta) -> Metric | Delta:
    def value(row, tool):
        x, w = expr.get(row, tool), row.weight
        return None if x is None or w is None else w * x
    name = f"Weighted[{expr.name}]"
    if isinstance(expr, Metric):
        return Metric(name, expr.direction, value, expr.full_row)
    return Delta(name, value)


def signed_power_mean(r, values):
    """Exact finite integer moments (the DSL uses 0 and 1)."""
    if type(r) is not int or r < 0 or not values:
        raise ValueError("expected a nonempty vector and nonnegative integer r")
    return sum((abs(x)**r if x > 0 else -abs(x)**r if x < 0 else 0
                for x in values), Fraction(0)) / len(values)


def PSI(r: int, vector: tuple[Delta, ...]) -> Delta:
    """Pointwise reduction of a vector, not over samples or competitors."""
    if type(r) is not int or r < 0 or not vector:
        raise ValueError("invalid PSI vector or exponent")
    if any(not isinstance(x, Delta) for x in vector):
        raise TypeError("PSI requires signed advantages")

    def value(row, rival):
        values = [x.get(row, rival) for x in vector]
        if any(x is None for x in values):
            return None
        return signed_power_mean(r, values)
    return Delta(f"PSI({r})", value)


def _report(status, rows, measured, **extra):
    missing = [row.id for row in rows if row.id not in measured]
    failed = [row.id for row in rows if row.candidate_failed]
    return {"status": status,
            "complete": bool(rows) and not missing and not failed
            and status not in ("unresolved", "unmeasured"),
            "expected": len(rows), "measured": len(measured),
            "missing_samples": missing, "candidate_failures": failed, **extra}


def _combine_status(parts):
    for status in ("fail", "unresolved"):
        if any(p["status"] == status for p in parts):
            return status
    return "pass"


@dataclass(frozen=True)
class Predicate:
    evaluate: Callable[[Panel], dict]


@dataclass(frozen=True)
class Objective:
    evaluate: Callable[[Panel], dict]


def Floor(best, worst, metric: Metric, *, over=All) -> Predicate:
    best, worst = rational(best), rational(worst)
    if metric.direction != 1 or not 0 <= best <= 1 or not 0 <= worst <= 1:
        raise ValueError("Floor needs a nonnegative higher-is-better metric")

    def evaluate(panel):
        rows = panel.select(over)
        measured, incomplete, violations = set(), [], []
        for row in rows:
            i = metric.get(row, CANDIDATE)
            rivals = [metric.get(row, a) for a in RIVALS]
            if i is None or (metric.full_row and None in rivals):
                continue
            observed = [x for x in rivals if x is not None]
            if not observed:
                continue
            measured.add(row.id)
            if None in rivals:
                incomplete.append(row.id)
            floor = max(best * max(observed), worst * min(observed))
            if i < floor:
                violations.append({"sample": row.id, "actual": str(i),
                                   "required": str(floor)})
        status = "fail" if violations else "pass"
        report = _report(status, rows, measured, metric=metric.name,
                         scope=over.value, violations=violations,
                         vacuous=not measured, partial_rival_samples=incomplete)
        if incomplete:
            report["complete"] = False
        return report
    return Predicate(evaluate)


def _proof_status(proof):
    if (proof.get("minimum_exponent") == 1
            and proof.get("positive_all_r_ge_1") is True
            and proof.get("zeros_r_ge_1") == []
            and not proof.get("proof_incomplete")
            and "negative_witness_r" not in proof
            and 0 < proof.get("psi1", 0) < float("inf")):
        return "pass"
    if ("negative_witness_r" in proof or proof.get("certificate") in
            ("negative_largest_uncancelled_term", "exact_cancellation")):
        return "fail"
    return "unresolved"


def Dominate(delta: Delta, *, over=All) -> Predicate:
    if not isinstance(delta, Delta):
        raise TypeError("Dominate requires signed advantages")

    def evaluate(panel):
        rows = panel.select(over)
        comparisons = {}
        for rival in RIVALS:
            pairs = {row.id: delta.get(row, rival) for row in rows}
            pairs = {name: x for name, x in pairs.items() if x is not None}
            proof = None
            status = "pass"
            if pairs:
                try:
                    proof = exact_grouped(tuple(sorted(Counter(pairs.values()).items())),
                                          minimum_exponent=1)
                    status = _proof_status(proof)
                except (ValueError, ArithmeticError):
                    status = "unresolved"
            comparisons[rival] = _report(status, rows, pairs, proof=proof,
                                         vacuous=not pairs)
        parts = tuple(comparisons.values())
        return {"status": _combine_status(parts),
                "complete": all(p["complete"] for p in parts),
                "metric": delta.name, "scope": over.value,
                "comparisons": comparisons}
    return Predicate(evaluate)


def Maximize(delta: Delta, *, over=All) -> Objective:
    if not isinstance(delta, Delta):
        raise TypeError("Maximize requires signed advantages")

    def evaluate(panel):
        rows = panel.select(over)
        measured, pair_mask = {}, {}
        for row in rows:
            values = {rival: delta.get(row, rival) for rival in RIVALS}
            observed = {a: x for a, x in values.items() if x is not None}
            if observed:
                measured[row.id] = signed_power_mean(1, list(observed.values()))
                pair_mask[row.id] = list(observed)
        value = signed_power_mean(1, list(measured.values())) if measured else None
        report = _report("objective" if measured else "unmeasured", rows, measured,
                       metric=delta.name, scope=over.value,
                       measured_samples=list(measured), pair_mask=pair_mask,
                       value_exact=exact_fraction_text(value) if value is not None else None,
                       value=float(value) if value is not None else None)
        report["complete"] = report["complete"] and all(
            len(v) == len(RIVALS) for v in pair_mask.values())
        return report
    return Objective(evaluate)


@dataclass(frozen=True)
class Qualification:
    expressions: tuple[Predicate | Objective, ...]

    def evaluate(self, panel: Panel):
        parts = [expr.evaluate(panel) for expr in self.expressions]
        if isinstance(self.expressions[0], Objective):
            return parts[0]
        return {"status": _combine_status(parts),
                "complete": all(p["complete"] for p in parts), "checks": parts}


def Q(*expressions: Predicate | Objective) -> Qualification:
    if not expressions or any(not isinstance(x, (Predicate, Objective))
                              for x in expressions):
        raise TypeError("Q requires predicates or a single objective")
    if any(isinstance(x, Objective) for x in expressions) and len(expressions) != 1:
        raise TypeError("cannot conjoin a continuous objective")
    return Qualification(expressions)


def EvidenceSummary(report):
    """Distinguish empirical pass, partial/no observations and completeness."""
    children = report.get("checks")
    if children is None and "comparisons" in report:
        children = list(report["comparisons"].values())
    if children is not None:
        summaries = [EvidenceSummary(c) for c in children]
        measured = sum(x["measured"] for x in summaries)
        vacuous = sum(x["vacuous_checks"] for x in summaries)
        total = sum(x["checks"] for x in summaries)
    else:
        measured = report.get("measured", 0)
        vacuous = int(measured == 0)
        total = 1
    return {"measured": measured, "vacuous_checks": vacuous, "checks": total,
            "vacuous": measured == 0, "partly_vacuous": 0 < vacuous < total,
            "empirical_pass": Pass(report) and total > 0 and vacuous == 0,
            "evidence_complete": Complete(report)}


def Pass(report):
    return report["status"] == "pass"


def Complete(report):
    return report["complete"] is True
