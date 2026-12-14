"""Molecule-identity sensitivity for the support metrics; not a gate.

The k-mer, read-supported-continuity and paired-read-consistency evaluators
count one molecule per byte-identical trimmed pair (both mates, qualities
included).  That rule is a policy choice: PCR duplicates that differ by a
sequencing error stay separate molecules, so they can manufacture support
that no independent molecule provides.  This module chooses no identity rule.
It re-reads one shared original-pair sample and reports how the molecule
denominator and the read k-mer reliability strata change under an explicit
ladder of substitution tolerances, so the choice can be made from exact
evidence instead of one arbitrary rule.

The evaluators, their schemas and their implementation digests are untouched:
nothing here is imported by them, and these reports are not proofs, carry no
stage identity and never enter the signed publication snapshot.  The
production identity, every gate, ranking and qualification policy are
unchanged.
"""
import argparse
from collections import Counter
from dataclasses import asdict
import hashlib
import json

from benchmarks.read_metrics_oracle import (
    Config, DNA, original_pair_sample, trim_adapter, windows,
)

SCHEMA = "read-metrics-duplicate-identity-v1"
POLICY = "duplicate-identity-sensitivity-diagnostic-v1"
DISTANCES = (0, 1, 2)
MAX_DISTANCES = 8
MAX_DISTANCE = 4
MAX_BASE_COMPARISONS = 20_000_000
LIMITATIONS = (
    "a substitution ladder is analysis metadata, not a metric identity: "
    "the signed snapshot still carries exactly the production "
    "byte-identical molecule rule",
    "sequence-only clustering ignores qualities; distance zero already "
    "merges pairs that the production rule keeps apart when only their "
    "quality strings differ",
    "Hamming distance permits substitutions only: a pair with different "
    "trimmed mate lengths is never merged, and indels or error correction "
    "are not modelled",
    "transitive closure can merge a chain of pairs even when its endpoints "
    "exceed the tolerance; component sizes are reported so that is visible",
    "the bottom-k original-pair sample is deterministic but finite; the "
    "measured merge counts inherit its sampling variance",
    "one fixture set cannot calibrate an absolute identity tolerance for a "
    "library of different depths and error rates",
)


def _distances(distances):
    """Validate the requested ladder and always include the exact point."""
    if not isinstance(distances, (tuple, list)):
        raise ValueError("distances must be a tuple or list")
    if not 1 <= len(distances) <= MAX_DISTANCES:
        raise ValueError("distance count is outside the bounded range")
    if not all(type(value) is int and 0 <= value <= MAX_DISTANCE
               for value in distances):
        raise ValueError("distances must be small nonnegative integers")
    if any(left >= right for left, right in zip(distances, distances[1:])):
        raise ValueError("distances must be strictly increasing")
    ladder = tuple(sorted(set(distances) | {0}))
    if len(ladder) > MAX_DISTANCES:
        raise ValueError("distance count is outside the bounded range")
    return ladder


def _validate_read(seq, qual):
    """Same accepted read shape as the support evaluators."""
    if (not seq or len(seq) != len(qual) or set(seq) - (DNA | {"N"})
            or any(not 33 <= ord(q) <= 126 for q in qual)):
        raise ValueError("invalid paired read")


def _identity(parts):
    """Opaque digest of ordered text parts; identifiers never leave here."""
    digest = hashlib.sha256()
    for text in parts:
        raw = text.encode()
        digest.update(len(raw).to_bytes(8, "big") + raw)
    return digest.digest()


class _Components:
    """Deterministic union-find over sampled-pair indices."""

    def __init__(self, size):
        self.parent = list(range(size))

    def find(self, item):
        root = item
        while self.parent[root] != root:
            root = self.parent[root]
        while self.parent[item] != root:
            self.parent[item], item = root, self.parent[item]
        return root

    def union(self, left, right):
        left, right = self.find(left), self.find(right)
        if left != right:
            # The smaller index is the representative, independent of order.
            if right < left:
                left, right = right, left
            self.parent[right] = left

    def groups(self):
        members = {}
        for index in range(len(self.parent)):
            members.setdefault(self.find(index), []).append(index)
        return list(members.values())


def _distance(left, right, limit):
    """Substitution count with early exit; also returns compared bases.

    A pair farther than ``limit`` stops as soon as the count exceeds it, so
    the returned comparison count is the actual work done, not the mate
    length.
    """
    count = compared = 0
    for a, b in zip(left, right):
        compared += 1
        if a != b:
            count += 1
            if count > limit:
                return count, compared
    return count, compared


def _cluster(sequences, distance, budget):
    """Component member groups at one substitution tolerance.

    ``sequences`` is the list of trimmed mate-sequence pairs.  Pairs with
    different mate lengths are never compared.  ``budget`` is a mutable
    one-element list carrying the remaining base comparisons across the
    whole ladder, so a pathological sample refuses instead of running
    unbounded.  Exact sequence-identity groups are united first, which makes
    a large duplicate family free.
    """
    components = _Components(len(sequences))
    exact = {}
    for index, pair in enumerate(sequences):
        exact.setdefault(pair, []).append(index)
    for members in exact.values():
        for other in members[1:]:
            components.union(members[0], other)
    if distance == 0:
        # Distinct exact sequences differ by at least one base, so no
        # cross-group pair can meet a zero tolerance.
        return components.groups()
    buckets = {}
    for index, (left, right) in enumerate(sequences):
        buckets.setdefault((len(left), len(right)), []).append(index)
    for members in buckets.values():
        for offset, left_index in enumerate(members):
            left = sequences[left_index]
            for right_index in members[offset + 1:]:
                if components.find(left_index) == components.find(right_index):
                    continue
                right = sequences[right_index]
                total = compared = 0
                for a, b in ((left[0], right[0]), (left[1], right[1])):
                    count, used = _distance(a, b, distance - total)
                    total += count
                    compared += used
                    if total > distance:
                        break
                if budget[0] < compared:
                    raise ValueError("molecule comparison budget exceeded")
                budget[0] -= compared
                if total <= distance:
                    components.union(left_index, right_index)
    return components.groups()


def _groups_from_identity(identity, size):
    """Member groups for one exact identity function over indices."""
    groups = {}
    for index in range(size):
        groups.setdefault(identity(index), []).append(index)
    return list(groups.values())


def _histogram(groups):
    """Compact component-size histogram: {component_size: component_count}."""
    counts = Counter(len(members) for members in groups)
    return {str(size): count for size, count in sorted(counts.items())}


def _kmer_sets(materialized, cfg):
    """Per-pair canonical read k-mer sets under the shared quality policy."""
    sets, unique = [], set()
    for left, right in materialized:
        words = set()
        for seq, qual in (left, right):
            words.update(word for _, word in windows(seq, cfg.k, qual, cfg.min_q))
        sets.append(words)
        unique.update(words)
        if len(unique) > cfg.max_unique_windows:
            raise ValueError("distinct read-window budget exceeded")
    return sets


def _support(sets, groups):
    """Support counts when each component contributes one molecule."""
    counts = Counter()
    for members in groups:
        words = set()
        for index in members:
            words.update(sets[index])
        counts.update(words)
    return counts


def _summary(counts, baseline, cfg):
    """Reliability strata and their change against the production rule."""
    if not counts:
        return {"observed_read_kmers": None, "reliable_read_kmers": None,
                "reliable_shared_with_production": None,
                "reliable_gained": None, "reliable_lost": None,
                "support_changed_words": None}
    reliable = {word for word, support in counts.items()
                if support >= cfg.min_pairs}
    if baseline is None:
        return {"observed_read_kmers": len(counts),
                "reliable_read_kmers": len(reliable),
                "reliable_shared_with_production": None,
                "reliable_gained": None, "reliable_lost": None,
                "support_changed_words": None}
    base_reliable = {word for word, support in baseline.items()
                     if support >= cfg.min_pairs}
    shared = reliable & base_reliable
    return {
        "observed_read_kmers": len(counts),
        "reliable_read_kmers": len(reliable),
        "reliable_shared_with_production": len(shared),
        "reliable_gained": len(reliable - base_reliable),
        "reliable_lost": len(base_reliable - reliable),
        "support_changed_words": sum(
            1 for word in set(counts) | set(baseline)
            if counts.get(word, 0) != baseline.get(word, 0)),
    }


def evaluate(pairs, cfg=Config(), distances=DISTANCES):
    """Measure molecule-denominator and reliability sensitivity on one sample.

    ``pairs`` yields ``((sequence, ASCII Phred+33), (...))`` exactly like the
    frozen support evaluators.  The production identity is reproduced
    byte-for-byte (trimmed sequence and qualities of both mates); each
    requested substitution tolerance additionally groups pairs whose trimmed
    sequences have equal mate lengths and at most that many differing bases
    in total.  Missing is never zero: with no sampled pairs every read-derived
    value is unavailable, and with no usable read k-mer the support counts are
    unavailable too.
    """
    ladder = _distances(distances)
    materialized = []
    seen = 0
    for left, right in pairs:
        if seen >= cfg.max_pairs:
            raise ValueError("pair budget exceeded: explicitly sample upstream")
        _validate_read(*left)
        _validate_read(*right)
        materialized.append((trim_adapter(left, cfg.adapter_trim_min),
                             trim_adapter(right, cfg.adapter_trim_min)))
        seen += 1
    production_groups = _groups_from_identity(
        lambda index: _identity(
            (*materialized[index][0], *materialized[index][1])),
        len(materialized))
    sequences = [(pair[0][0], pair[1][0]) for pair in materialized]
    budget = [MAX_BASE_COMPARISONS]
    variants = {distance: _cluster(sequences, distance, budget)
                for distance in ladder}
    sets = _kmer_sets(materialized, cfg)
    baseline = _support(sets, production_groups)
    production_summary = _summary(baseline, None, cfg)
    report = {
        "schema": SCHEMA,
        "policy": POLICY,
        "qualification_claim": False,
        "config": asdict(cfg),
        "distances": list(ladder),
        "production": {
            "identity": "byte-identical trimmed sequence+qualities",
            "pairs": len(materialized),
            "molecules": len(production_groups),
            "duplicate_pairs": len(materialized) - len(production_groups),
            "component_sizes": _histogram(production_groups),
            **production_summary,
        },
        "variants": {
            f"hamming_{distance}": {
                "distance": distance,
                "molecules": len(groups),
                "merged_production_molecules":
                    len(production_groups) - len(groups),
                "multi_member_pairs": sum(
                    len(members) for members in groups if len(members) > 1),
                "largest_component": max(
                    (len(members) for members in groups), default=0),
                "component_sizes": _histogram(groups),
                **_summary(_support(sets, groups), baseline, cfg),
            }
            for distance, groups in variants.items()
        },
        "limitations": list(LIMITATIONS),
    }
    report["status"] = ("no_reads" if not seen else "measured" if baseline
                        else "no_usable_reads")
    return report


def _sizes(histogram):
    """Expand a validated size histogram into a descending size list."""
    if not isinstance(histogram, dict):
        raise ValueError("invalid duplicate-identity component histogram")
    sizes = []
    for size, count in histogram.items():
        if (type(size) is not str or not size.isdigit()
                or type(count) is not int or count < 1 or int(size) < 1):
            raise ValueError("invalid duplicate-identity component histogram")
        sizes.extend([int(size)] * count)
    return sorted(sizes, reverse=True)


def validate(report):
    """Recheck schema, configuration, component arithmetic and strata sums."""
    base = {"schema", "policy", "qualification_claim", "config", "status",
            "distances", "production", "variants", "limitations"}
    if (not isinstance(report, dict) or set(report) not in (
            base, base | {"sampling"})
            or report.get("qualification_claim") is not False
            or report.get("schema") != SCHEMA or report.get("policy") != POLICY
            or not isinstance(report.get("config"), dict)
            or not isinstance(report.get("production"), dict)
            or not isinstance(report.get("variants"), dict)
            or report.get("limitations") != list(LIMITATIONS)):
        raise ValueError("invalid duplicate-identity report")
    try:
        cfg = Config(**report["config"])
    except (TypeError, ValueError) as error:
        raise ValueError("invalid duplicate-identity configuration") from error
    if (report["config"] != asdict(cfg)
            or any(type(report["config"][name]) is not type(value)
                   for name, value in asdict(Config()).items())):
        raise ValueError("duplicate-identity configuration is not canonical")
    if "sampling" in report:
        sampling = report["sampling"]
        if (not isinstance(sampling, dict)
                or set(sampling) != {"method", "original_pair_count"}
                or sampling["method"] != "bottom-k"
                or type(sampling["original_pair_count"]) is not int
                or sampling["original_pair_count"] < 0):
            raise ValueError("invalid duplicate-identity sampling record")
    if tuple(report["distances"]) != _distances(report["distances"]):
        raise ValueError("invalid duplicate-identity ladder")
    production = report["production"]
    expected_production = {
        "identity", "pairs", "molecules", "duplicate_pairs",
        "component_sizes", "observed_read_kmers", "reliable_read_kmers",
        "reliable_shared_with_production", "reliable_gained",
        "reliable_lost", "support_changed_words"}
    if (production.get("identity")
            != "byte-identical trimmed sequence+qualities"
            or set(production) != expected_production):
        raise ValueError("invalid duplicate-identity production row")
    production_sizes = _sizes(production["component_sizes"])
    pairs = production["pairs"]
    if (type(pairs) is not int or pairs < 0
            or production["molecules"] != len(production_sizes)
            or sum(production_sizes) != pairs
            or production["duplicate_pairs"] != pairs - production["molecules"]):
        raise ValueError("duplicate-identity production total differs")
    if "sampling" in report:
        original = report["sampling"]["original_pair_count"]
        if pairs != min(cfg.max_pairs, original):
            raise ValueError("duplicate-identity sampling record differs")
    if set(report["variants"]) != {
            f"hamming_{distance}" for distance in report["distances"]}:
        raise ValueError("invalid duplicate-identity variants")
    previous_molecules = production["molecules"]
    for distance in report["distances"]:
        row = report["variants"][f"hamming_{distance}"]
        sizes = _sizes(row["component_sizes"])
        if (row.get("distance") != distance
                or row.get("molecules") != len(sizes)
                or sum(sizes) != pairs
                or row.get("merged_production_molecules")
                != production["molecules"] - row["molecules"]
                or row.get("multi_member_pairs")
                != sum(size for size in sizes if size > 1)
                or row.get("largest_component") != max(sizes, default=0)):
            raise ValueError("duplicate-identity component arithmetic differs")
        if row["molecules"] > previous_molecules:
            raise ValueError("duplicate-identity variant splits production groups")
        previous_molecules = row["molecules"]
        if row["observed_read_kmers"] != production["observed_read_kmers"]:
            raise ValueError("duplicate-identity support universe differs")
        for name in ("observed_read_kmers", "reliable_read_kmers",
                     "reliable_shared_with_production",
                     "reliable_gained", "reliable_lost",
                     "support_changed_words"):
            if type(row.get(name)) not in (int, type(None)):
                raise ValueError("invalid duplicate-identity support count")
        if row["observed_read_kmers"] is None:
            if any(row[name] is not None for name in (
                    "reliable_read_kmers",
                    "reliable_shared_with_production",
                    "reliable_gained", "reliable_lost",
                    "support_changed_words")):
                raise ValueError("missing duplicate-identity support claimed")
            continue
        if production["observed_read_kmers"] is None:
            raise ValueError("variant support without production support")
        shared = row["reliable_shared_with_production"]
        if (type(shared) is not int
                or not 0 <= shared <= min(row["reliable_read_kmers"],
                                         production["reliable_read_kmers"])
                or row["reliable_gained"]
                != row["reliable_read_kmers"] - shared
                or row["reliable_lost"]
                != production["reliable_read_kmers"] - shared
                or row["reliable_gained"] + row["reliable_lost"]
                > row["support_changed_words"]):
            raise ValueError("duplicate-identity reliability arithmetic differs")
    if report["status"] != ("no_reads" if not pairs else "measured"
                            if production["observed_read_kmers"]
                            else "no_usable_reads"):
        raise ValueError("duplicate-identity status differs from denominator")
    if pairs == 0 and (production["observed_read_kmers"] is not None
                       or any(row["observed_read_kmers"] is not None
                              for row in report["variants"].values())):
        raise ValueError("no-read sample cannot define duplicate identity")
    return report


def describe_duplicate_identity_policy():
    """Document the production identity, the ladder and the missingness."""
    return {
        "schema": SCHEMA,
        "policy": POLICY,
        "production_identity": (
            "one molecule per byte-identical trimmed pair: both mates' "
            "sequences and ASCII Phred qualities, after exact terminal "
            "standard-adapter trimming"),
        "sequence_identity": (
            "one molecule per distinct trimmed mate-sequence pair, ignoring "
            "qualities"),
        "substitution_identity": (
            "transitive closure of equal-mate-length pairs whose total "
            "substitutions across both trimmed mates are at most the "
            "requested distance; different mate lengths never merge"),
        "ladder": {"default": list(DISTANCES), "maximum": MAX_DISTANCES,
                   "maximum_distance": MAX_DISTANCE,
                   "exact_point_always_evaluated": True},
        "reported": (
            "per tolerance: molecule total, components merged into the "
            "production groups, pairs in multi-member components, largest "
            "component, the component-size histogram, and read k-mer "
            "observed/reliable totals with reliable words gained and lost "
            "against the production molecule rule"),
        "units": "counts (molecules, pairs, words); no fraction is chosen",
        "direction": (
            "informational: more merging means fewer independent molecules, "
            "but the tolerance itself is a policy choice"),
        "missingness": (
            "no sampled pairs: status no_reads and every read-derived count "
            "unavailable; sampled pairs but no usable read k-mer: "
            "no_usable_reads with unavailable support counts; zero is a "
            "measured count"),
        "publication": (
            "diagnostic only: reports are not proofs, have no stage "
            "identity and never enter the signed snapshot"),
        "limitations": list(LIMITATIONS),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("reads1", "reads2"):
        parser.add_argument("--" + name, required=True)
    parser.add_argument(
        "--distances", default=",".join(str(value) for value in DISTANCES),
        help="comma-separated strictly increasing substitution tolerances")
    defaults = Config()
    for name, value in asdict(defaults).items():
        parser.add_argument(
            "--" + name.replace("_", "-"), type=type(value), default=value)
    args = vars(parser.parse_args())
    reads1, reads2 = (args.pop(key) for key in ("reads1", "reads2"))
    distances = tuple(int(item) for item in args.pop("distances").split(","))
    cfg = Config(**args)
    pairs, total = original_pair_sample(reads1, reads2, cfg.max_pairs)
    report = evaluate(pairs, cfg, distances)
    report["sampling"] = {"method": "bottom-k", "original_pair_count": total}
    print(json.dumps(report, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    main()
