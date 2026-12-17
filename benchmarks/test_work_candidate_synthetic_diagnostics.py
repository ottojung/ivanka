"""Candidate backfill reuses scientific validators and retains the image binding."""
import copy
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from benchmarks import read_metrics_continuity, read_metrics_kmer_support
from benchmarks import work_candidate_synthetic_diagnostics as c
from benchmarks.assembler_bench import continuity_support, kmer_support
from benchmarks.read_metrics_oracle import rc
from benchmarks.work_retained_rival_refresh import revalidate_records


class CandidateDiagnostics(unittest.TestCase):
    def fixture(self):
        seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
        pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
        binding = {"sample": "H001", "identity": "a"*64, "batch": "/arm",
                   "uncovered_sha256": "b"*64}
        base = c.base_proof(binding, len(pairs), len(pairs))
        report = {"schema": c.SCHEMA, "qualification_claim": False, "binding": binding,
                  "base": base, "mode": "fast", "instructions": None,
                  "coverage": {"status": "no_eligible_uncovered_sequence"},
                  "clipping": {"status": "no_primary_mapped_bases"},
                  "clipping_policy": {"binary_sha256": "c"*64, "version": "test",
                                      "flags": list(c.FLAGS), "method": c.METHOD,
                                      "reference_policy": c.REFERENCE_POLICY},
                  "continuity": continuity_support.make_proof(
                      base, "uncovered", read_metrics_continuity.evaluate([seq], pairs)),
                  "kmer": kmer_support.make_proof(
                      base, "uncovered", read_metrics_kmer_support.evaluate([seq], pairs))}
        return binding, report

    def test_measured_values_and_exact_version_rebinding(self):
        binding, report = self.fixture()
        version = {"identity": binding["identity"]}
        kw = {"aligner_sha": "c"*64, "aligner_version": "test"}
        with patch.object(c, "bind", return_value=(binding, (), b"", {})):
            rows = c.records(version, report, "source", **kw)
            self.assertEqual({r["metric"] for r in rows},
                             {"continuity", "kmer_precision", "kmer_recall"})
            self.assertEqual(revalidate_records({}, rows, reader=lambda _: report,
                                               version=version, **kw),
                             {"continuity": 1, "kmer_precision": 1, "kmer_recall": 1})
            with self.assertRaisesRegex(ValueError, "exact version"):
                revalidate_records({}, rows, reader=lambda _: report, **kw)
            with self.assertRaisesRegex(ValueError, "source/value differs"):
                revalidate_records({}, [{**rows[0], "value": "99999"}],
                                   reader=lambda _: report, version=version, **kw)
            for key, value in (("binding", {**binding, "identity": "d"*64}),
                               ("instructions", 100)):
                bad = {**report, key: value}
                with self.subTest(key=key), self.assertRaises(ValueError):
                    c.records(version, bad, "source", **kw)
            bad = copy.deepcopy(report)
            bad["kmer"]["values"]["molecule_kmer_precision"] = 0
            with self.assertRaises(ValueError):
                c.records(version, bad, "source", **kw)

    def test_physical_binder_uses_original_reads_and_exact_signed_receipt(self):
        with TemporaryDirectory() as temp:
            batch = Path(temp)
            name = "physical-canary-R042"
            folder = batch / name
            folder.mkdir()
            (batch / "prepared_manifest.json").write_text(json.dumps(
                {"explicit_case_list": [name]}))
            reads = [batch / "R1.fastq.gz", batch / "R2.fastq.gz"]
            for path, content in zip(reads, (b"read1", b"read2"), strict=True):
                path.write_bytes(content)
            pins = {"reads/R1.fastq.gz": c.ctl.sha256(reads[0]),
                    "reads/R2.fastq.gz": c.ctl.sha256(reads[1])}
            raw = b"uncovered stage"
            (folder / "conseq_all.csv").write_bytes(raw)
            pin = c.vp.digest(raw)
            arm = {"status": "success", "uncovered_alignment": {
                "uncovered": {"output_sha256": pin}}}
            fingerprint = c.ctl.input_fingerprint(pins)
            row = {"case_id": name, "case_hashes": pins, "input_sha256": fingerprint,
                   "result": arm}
            (folder / "case.json").write_text(json.dumps(row))
            (batch / "results.jsonl").write_text(json.dumps(row) + "\n")
            (folder / "terminal_evidence.json").write_text(json.dumps(
                {"metrics": {"outputs": {"conseq_all.csv": {"sha256": pin}}}}))
            case = {"cohort": "real", "canonical_alias": "R042", "outcome": "success",
                    "input_sha256": fingerprint, "evidence_sha256": c.vp.digest(c.vp.encode(arm))}
            version = {"kind": "image", "tool": "ivanka", "identity": "a"*64,
                       "container_image_id": "a"*64, "source_commit": "b"*40, "cases": [case]}
            spec = {"cases": {name: {"reads_dir": str(batch),
                                   "r1": reads[0].name, "r2": reads[1].name}}}
            with patch.object(c.p0rb, "canonical_inputs", return_value=(
                    {"R042": {"input_sha256": fingerprint}}, {"R042": pins}, None)), \
                 patch.object(c.physical, "batch_rows", return_value=[("R042", fingerprint, arm)]), \
                 patch.object(c.p0rb, "verify_seal") as verify, \
                 patch.object(c.p0rb, "load_pinned_json", return_value=(spec, None)):
                binding, selected, stage, result = c.bind(batch, version)
                self.assertEqual((selected, stage, result), (tuple(reads), raw, arm))
                self.assertEqual(binding["sample"], "R042")
                self.assertEqual(c.report_schema(binding), c.PHYSICAL_SCHEMA)
                self.assertEqual(binding["evidence_sha256"], case["evidence_sha256"])
                verify.assert_called_once_with(batch, row, pins, version["identity"])
                with self.assertRaisesRegex(ValueError, "signed observation"):
                    c.bind(batch, {**version, "cases": [{**case, "evidence_sha256": "f"*64}]})
                reads[0].write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "read pair differs"):
                    c.bind(batch, version)
                reads[0].write_bytes(b"read1")
                (folder / "conseq_all.csv").write_bytes(b"changed")
                with self.assertRaisesRegex(ValueError, "uncovered stage differs"):
                    c.bind(batch, version)

    def test_physical_schema_and_rebind_share_existing_metric_validation(self):
        binding, report = self.fixture()
        binding = {**binding, "sample": "R042"}
        # Regenerate the proof for the physical binding.
        seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
        pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
        base = c.base_proof(binding, len(pairs), len(pairs))
        report = {**report, "schema": c.PHYSICAL_SCHEMA, "binding": binding, "base": base,
                  "continuity": continuity_support.make_proof(
                      base, "uncovered", read_metrics_continuity.evaluate([seq], pairs)),
                  "kmer": kmer_support.make_proof(
                      base, "uncovered", read_metrics_kmer_support.evaluate([seq], pairs))}
        version = {"identity": binding["identity"]}
        kw = {"aligner_sha": "c"*64, "aligner_version": "test"}
        with patch.object(c, "bind", return_value=(binding, (), b"", {})):
            rows = c.records(version, report, "source", **kw)
            self.assertEqual({r["sample"] for r in rows}, {"R042"})
            self.assertEqual(revalidate_records({}, rows, reader=lambda _: report,
                                               version=version, **kw),
                             {"continuity": 1, "kmer_precision": 1, "kmer_recall": 1})
            with self.assertRaisesRegex(ValueError, "source differs"):
                c.records(version, {**report, "schema": c.SCHEMA}, "source", **kw)

    def test_retained_replay_after_batch_removal_and_source_conflicts(self):
        import shutil

        for name, alias, cohort in (("physical-canary-R042", "R042", "real"),
                                    ("adapter_tails-s000", "H001", "synthetic")):
            with self.subTest(cohort=cohort), TemporaryDirectory() as temp:
                root = Path(temp)
                batch = root / "batch"
                folder = batch / name
                folder.mkdir(parents=True)
                reads = (root / "R1.fastq.gz", root / "R2.fastq.gz")
                for path, content in zip(reads, (b"read1", b"read2"), strict=True):
                    path.write_bytes(content)
                pins = {f"reads/R{i}.fastq.gz": c.ctl.sha256(path)
                        for i, path in enumerate(reads, 1)}
                fingerprint = c.ctl.input_fingerprint(pins)
                image, source = "a"*64, "b"*40
                raw = b"uncovered stage"
                pin = c.vp.digest(raw)
                arm = {"status": "success", "sha256": image,
                       "truth_used_at_assembly_time": False,
                       "source_hashes": {"image_id": image, **pins},
                       "uncovered_alignment": {"uncovered": {"output_sha256": pin}}}
                row = {"case_id": name, "case_hashes": pins, "input_sha256": fingerprint,
                       "result": arm, "candidate_image": image, "candidate_source_commit": source,
                       "guard": {"status": "completed"}}
                case_bytes = (json.dumps(row) + "\n").encode()
                seal = {"sealed": True, "candidate": arm, "guard": row["guard"],
                        "source_hashes": arm["source_hashes"],
                        "metrics": {"outputs": {"conseq_all.csv": {"sha256": pin}}}}
                if cohort == "synthetic":
                    seal["case_sha256"] = c.vp.digest(case_bytes)
                seal_bytes = (json.dumps(seal) + "\n").encode()
                (folder / "case.json").write_bytes(case_bytes)
                (folder / "terminal_evidence.json").write_bytes(seal_bytes)
                (folder / "conseq_all.csv").write_bytes(raw)
                case = {"cohort": cohort, "canonical_alias": alias, "outcome": "success",
                        "input_sha256": fingerprint, "evidence_sha256": c.vp.digest(c.vp.encode(arm))}
                version = {"kind": "image", "tool": "ivanka", "identity": image,
                           "container_image_id": image, "source_commit": source, "cases": [case]}
                args = (alias, fingerprint, pins, reads, cohort)
                binding, _, _, _ = c.bind_outputs(
                    batch, version, row, alias, fingerprint, arm, reads, pins, cohort=cohort)
                _, report = self.fixture()
                seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
                pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
                base = c.base_proof(binding, len(pairs), len(pairs))
                report.update(schema=c.report_schema(binding), binding=binding, base=base,
                              continuity=continuity_support.make_proof(
                                  base, "uncovered", read_metrics_continuity.evaluate([seq], pairs)),
                              kmer=kmer_support.make_proof(
                                  base, "uncovered", read_metrics_kmer_support.evaluate([seq], pairs)))
                kwargs = {"aligner_sha": "c"*64, "aligner_version": "test"}
                with patch.object(c, "canonical_source", return_value=args), \
                     patch.object(c, "bind", return_value=(binding, reads, raw, arm)):
                    original = c.records(version, report, "source", **kwargs)
                    retained = c.retain_report(version, report, **kwargs)
                    self.assertNotIn("retained_source", report)
                shutil.rmtree(batch)
                with patch.object(c, "canonical_source", return_value=args), \
                     patch.object(c, "bind", side_effect=AssertionError("missing original batch")):
                    self.assertEqual(c.records(version, retained, "source", **kwargs), original)
                    self.assertEqual(revalidate_records({}, original, reader=lambda _, report=retained: report,
                                                       version=version, **kwargs),
                                     {"continuity": 1, "kmer_precision": 1, "kmer_recall": 1})
                    changed = {**version, "cases": [{**case, "evidence_sha256": "f"*64}]}
                    with self.assertRaisesRegex(ValueError, "signed observation"):
                        c.records(changed, retained, "source", **kwargs)
                    bad = copy.deepcopy(retained)
                    bad["retained_source"]["uncovered"] = "different sequence"
                    with self.assertRaisesRegex(ValueError, "uncovered stage differs"):
                        c.records(version, bad, "source", **kwargs)
                    bad = copy.deepcopy(retained)
                    bad["binding"]["case_sha256"] = "f"*64
                    with self.assertRaisesRegex(ValueError, "source differs"):
                        c.records(version, bad, "source", **kwargs)
                    bad = copy.deepcopy(retained)
                    tampered = json.loads(bad["retained_source"]["seal"])
                    tampered["sealed"] = False
                    bad["retained_source"]["seal"] = json.dumps(tampered)
                    with self.assertRaisesRegex(ValueError, "terminal seal differs"):
                        c.records(version, bad, "source", **kwargs)
                    reads[0].write_bytes(b"changed")
                    with self.assertRaisesRegex(ValueError, "read pair differs"):
                        c.records(version, retained, "source", **kwargs)

    def test_historical_recovery_requires_previously_adopted_exact_report(self):
        with TemporaryDirectory() as temp:
            root = Path(temp)
            image, source = "a"*64, "b"*40
            raw = b"uncovered stage"
            reads = (root / "R1.fastq.gz", root / "R2.fastq.gz")
            for path in reads:
                path.write_bytes(b"original reads")
            pins = {f"reads/R{i}.fastq.gz": c.ctl.sha256(path)
                    for i, path in enumerate(reads, 1)}
            fingerprint = c.ctl.input_fingerprint(pins)
            case = {"cohort": "synthetic", "canonical_alias": "H001",
                    "outcome": "success", "input_sha256": fingerprint,
                    "evidence_sha256": "d"*64,
                    "diagnostics": {"kernel_instructions_user": 123}}
            version = {"kind": "image", "tool": "ivanka", "identity": image,
                       "container_image_id": image, "source_commit": source, "cases": [case]}
            binding, report = self.fixture()
            binding.update(source_commit=source, case_id="adapter_tails-s000",
                           reads=pins, input_sha256=fingerprint,
                           evidence_sha256=case["evidence_sha256"],
                           uncovered_sha256=c.vp.digest(raw))
            seq = "CCGTAATGCCTTTCCCTAACAATGGCGTCGTAGAGAAAGCTAGCTAC"
            pairs = [((seq, q * len(seq)), (rc(seq), q * len(seq))) for q in "IJK"]
            base = c.base_proof(binding, len(pairs), len(pairs))
            report.update(base=base, instructions=123,
                          continuity=continuity_support.make_proof(
                              base, "uncovered", read_metrics_continuity.evaluate([seq], pairs)),
                          kmer=kmer_support.make_proof(
                              base, "uncovered", read_metrics_kmer_support.evaluate([seq], pairs)))
            kwargs = {"aligner_sha": "c"*64, "aligner_version": "test"}
            original = root / "old.json"
            original.write_text(json.dumps(report))
            old = [{"kind": "metric", "sample": "H001", "tool": "ivanka",
                    "metric": metric, "value": str(value), "evidence": str(original)}
                   for metric, value in (
                       ("continuity", report["continuity"]["values"]["longest_supported_segment_nt"]),
                       ("kmer_precision", c.rational(report["kmer"]["values"]["molecule_kmer_precision"])),
                       ("kmer_recall", c.rational(report["kmer"]["values"]["molecule_kmer_recall"])),
                       ("retired_instructions", 123))]
            bundle = root / "prior.json"
            bundle.write_text(json.dumps({"schema": c.BUNDLE_SCHEMA, "identity": image,
                                         "source": source, "records": old}))
            recovered = {**report, "historical_source": {
                "prior_bundle": str(bundle), "prior_bundle_sha256": c.vp.digest(bundle.read_bytes()),
                "prior_report": str(original), "prior_report_sha256": c.vp.digest(original.read_bytes()),
                "uncovered": raw.decode()}}
            with patch.object(c, "canonical_source", return_value=(
                    "H001", fingerprint, pins, reads, "synthetic")), \
                 patch.object(c, "bind", side_effect=AssertionError("original batch absent")):
                rows = c.records(version, recovered, "new", **kwargs)
                self.assertEqual(rows, [{**r, "evidence": "new"} for r in old
                                        if r["metric"] != "retired_instructions"])
                self.assertEqual(c.retain_report(version, recovered, **kwargs), recovered)
                self.assertEqual(revalidate_records({}, rows, reader=lambda _: recovered,
                                                    version=version, **kwargs),
                                 {"continuity": 1, "kmer_precision": 1, "kmer_recall": 1})
                for key, value in (("uncovered", "changed"), ("prior_report_sha256", "f"*64),
                                   ("prior_bundle_sha256", "f"*64)):
                    bad = copy.deepcopy(recovered)
                    bad["historical_source"][key] = value
                    with self.subTest(key=key), self.assertRaises(ValueError):
                        c.records(version, bad, "new", **kwargs)
                with self.assertRaisesRegex(ValueError, "historical signed observation differs"):
                    c.records({**version, "cases": [{**case, "evidence_sha256": "f"*64}]},
                              recovered, "new", **kwargs)
                bundle.write_text(json.dumps({"schema": c.BUNDLE_SCHEMA, "identity": image,
                                             "source": source, "records": old[:-2]}))
                bad = copy.deepcopy(recovered)
                bad["historical_source"]["prior_bundle_sha256"] = c.vp.digest(bundle.read_bytes())
                with self.assertRaisesRegex(ValueError, "previously adopted value"):
                    c.records(version, bad, "new", **kwargs)

    def test_likelihood_budget_refusal_does_not_evaluate_discarded_prefix(self):
        from benchmarks import read_metrics_exact_factorized as scalar
        binding, _ = self.fixture()
        seq = "ACGT" * 100
        pairs = [(("ACGT" * 10, "I" * 40), ("ACGT" * 10, "I" * 40))] * 3
        cfg = c.Config()
        # One pair fits, but the complete sample does not.
        cap = scalar.evaluate([seq], pairs[:1], cfg,
                              cell_budget=10**9, compare_seeded=False)["charged_cells"]
        self.assertGreater(cap, 0)
        expected = scalar.evaluate([seq], pairs, cfg, cell_budget=cap, compare_seeded=False)
        self.assertEqual(expected["exact_status"], "budget_exceeded")
        with patch.object(c, "bind", return_value=(binding, (), b"", {})), \
             patch.object(c, "original_pair_sample", return_value=(pairs, len(pairs))), \
             patch.object(c.uncovered_consensus, "whole_seed_rows",
                          return_value={"x": ("x", seq)}), \
             patch.object(c.exact_likelihood, "CELL_BUDGET", cap), \
             patch.object(c.exact_likelihood, "verify_implementation"), \
             patch.object(c, "capture_retained", return_value={}), \
             patch.object(scalar, "oriented_log_sum", side_effect=AssertionError("placement evaluated")):
            report = c.calculate("/arm", {}, aligner=None, aligner_sha="",
                                 aligner_version="", scratch=None, likelihood_only=True)
            self.assertEqual(report["likelihood"], c.exact_likelihood.make_proof(
                report["base"], "uncovered", expected))

    def test_select_explicit_singletons_across_campaigns(self):
        with TemporaryDirectory() as temp, \
             patch.object(c.vp, "canonical", return_value={"adapter_tails-s000": ("H001",)}):
            root = Path(temp)
            version = {"source_commit": "a"*40, "identity": "b"*64}
            names = ["physical-canary-R001", "adapter_tails-s000"]
            batches = []
            for i, name in enumerate(names):
                batch = root / str(i) / name / "result"
                batch.mkdir(parents=True)
                (batch / "prepared_manifest.json").write_text(json.dumps(
                    {"explicit_case_list": [name]}))
                (batch.parent.parent / "campaign.json").write_text(json.dumps({
                    "candidate_source_commit": version["source_commit"],
                    "candidate_image": version["identity"],
                    "explicit_case_list": [name]}))
                batches.append(batch)
            expected = [("R001", batches[0]), ("H001", batches[1])]
            self.assertEqual(c.batch_inputs(version, batches=batches), expected)
            self.assertEqual(c.batch_inputs(version, campaign=root / "0"), expected[:1])
            with self.assertRaisesRegex(ValueError, "campaign identity differs"):
                c.batch_inputs({**version, "identity": "c"*64}, campaign=root / "0")
            with self.assertRaisesRegex(ValueError, "duplicate candidate"):
                c.batch_inputs(version, batches=[batches[0], batches[0]])
            with self.assertRaisesRegex(ValueError, "choose campaign or batches"):
                c.batch_inputs(version, campaign=root / "0", batches=batches)
            (batches[0] / "prepared_manifest.json").write_text(json.dumps(
                {"explicit_case_list": [names[1]]}))
            with self.assertRaisesRegex(ValueError, "campaign case differs"):
                c.batch_inputs(version, campaign=root / "0")
            (batches[0] / "prepared_manifest.json").write_text(json.dumps(
                {"explicit_case_list": names}))
            with self.assertRaisesRegex(ValueError, "ordinary singleton"):
                c.batch_inputs(version, batches=batches)

    def test_discover_pending_uses_exact_signed_receipts_and_reports_missing_sources(self):
        with TemporaryDirectory() as temp, \
             patch.object(c.vp, "canonical", return_value={
                 "adapter_tails-s000": ("H001",), "adapter_tails-s001": ("H002",),
                 "adapter_tails-s002": ("H003",), "adapter_tails-s003": ("H004",),
                 "adapter_tails-s004": ("H005",)}):
            root = Path(temp)
            registry = root / "registry"
            (registry / "ready").mkdir(parents=True)
            (registry / "requests").mkdir()
            image, source, snapshot = "a"*64, "b"*40, "c"*40
            cases = [{"cohort": "synthetic", "canonical_alias": f"H{i:03d}",
                      "outcome": "success", "evidence_sha256": str(i)*64}
                     for i in range(1, 6)]
            version = {"identity": image, "source_commit": source, "cases": cases}
            bundle = {"schema": c.BUNDLE_SCHEMA, "snapshot": snapshot, "source": source,
                      "identity": image, "records": [
                          {"kind": "metric", "tool": "ivanka", "sample": "H003",
                           "metric": metric} for metric in c.FAST_METRICS] + [
                          {"kind": "metric", "tool": "ivanka", "sample": "H003",
                           "metric": "likelihood"},
                          {"kind": "metric", "tool": "iva", "sample": "H002",
                           "metric": "likelihood"}]}

            def register(label, observations, *, candidate=image, source_commit=source,
                         campaign_image=image):
                campaign = root / label / "campaign.json"
                campaign.parent.mkdir()
                campaign.write_bytes(c.vp.encode({
                    "candidate_image": campaign_image, "candidate_source_commit": source,
                    "explicit_case_list": [f"adapter_tails-s{int(x['canonical_alias'][1:])-1:03d}"
                                           for x in observations]}))
                spec = campaign.parent / "version-source.json"
                spec.write_bytes(c.vp.encode({"schema": c.vp.CORE_CAMPAIGN,
                    "campaign_path": str(campaign), "campaign_sha256": c.vp.digest(campaign.read_bytes())}))
                req = c.vp.encode({"schema": c.vp.REQUEST, "kind": "core-campaign",
                                   "path": str(spec), "sha256": c.vp.digest(spec.read_bytes())})
                path = registry / "requests" / (c.vp.digest(req) + ".json")
                path.write_bytes(req)
                (registry / "ready" / path.name).write_bytes(c.vp.encode([
                    {"identity": candidate, "source_commit": source_commit, "cases": observations}]))
                return campaign.parent

            wrong = register("wrong-digest", [{**cases[0], "evidence_sha256": "f"*64}])
            other = register("other-image", [cases[1]], candidate="d"*64)
            broken = register("bad-campaign", [cases[3]], campaign_image="d"*64)
            absent = register("a-deleted-batch", [cases[0]])
            good = register("b-exact-batch", [cases[0], cases[2], cases[4]])
            variant = register("variant", [{**cases[1], "input_variant": "f"*64}])
            valid = good / "adapter_tails-s000" / "result"
            out = root / "out"
            out.mkdir()
            (out / "H005.json").write_text(json.dumps(
                {"mode": "fast", "binding": {"sample": "H005"}}))
            missing = c.missing_reports(version, bundle, snapshot, likelihood_only=False)
            self.assertEqual(set(missing), {"H001", "H002", "H004", "H005"})
            self.assertEqual(set(c.missing_reports(version, bundle, snapshot, likelihood_only=True)),
                             set(missing))
            for key in ("identity", "source", "snapshot"):
                with self.assertRaisesRegex(ValueError, "exact snapshot and candidate"):
                    c.missing_reports(version, {**bundle, key: "different"}, snapshot,
                                      likelihood_only=False)

            def bind(batch, version):
                if batch == valid:
                    return {"sample": "H001", "evidence_sha256": cases[0]["evidence_sha256"]}, (), b"", {}
                if batch.parent.parent == absent:
                    raise FileNotFoundError("original batch deleted")
                raise AssertionError(f"must not bind {batch}")

            with patch.object(c, "bind", side_effect=bind) as bound, \
                 patch.object(c, "records") as replay:
                selected, report = c.discover_pending(
                    version, registry, bundle, snapshot, out,
                    aligner_sha="f"*64, aligner_version="test")
                self.assertEqual(selected, [("H001", valid)])
                self.assertEqual(report["existing_reports"], ["H005"])
                self.assertEqual(set(report["unavailable"]), {"H002", "H004"})
                self.assertEqual(len(report["registry_errors"]), 1)
                self.assertIn("campaign identity differs", report["registry_errors"][0]["error"])
                self.assertEqual(report["unavailable"]["H004"], report["registry_errors"])
                self.assertEqual(bound.call_count, 2)
                replay.assert_called_once()
                self.assertTrue(all(p not in str(bound.call_args_list)
                                    for p in map(str, (wrong, other, broken, variant))))
                (out / "H005.json").write_text(json.dumps(
                    {"mode": "likelihood", "binding": {"sample": "H005"}}))
                with self.assertRaisesRegex(ValueError, "report sample or mode differs"):
                    c.discover_pending(version, registry, bundle, snapshot, out,
                                       aligner_sha="f"*64, aligner_version="test")

    def test_scoped_discovery_selects_only_requested_pending_aliases(self):
        version = {"identity":"a"*64, "source_commit":"b"*40, "cases":[
            {"canonical_alias":name, "outcome":"success", "evidence_sha256":str(i)*64}
            for i,name in enumerate(("R001","R002","H001","H002"),1)]}
        snapshot = "c"*40
        bundle = {"schema":c.BUNDLE_SCHEMA, "snapshot":snapshot, "source":"b"*40,
                  "identity":"a"*64, "records":[
                      {"kind":"metric","tool":"ivanka","sample":"R002","metric":m}
                      for m in c.FAST_METRICS]}
        with TemporaryDirectory() as temp:
            batch = Path(temp)/"batch"
            kw = dict(aligner_sha="d"*64, aligner_version="test")
            with (patch.object(c,"registry_candidates", return_value=({"R001":{batch}},[])) as find,
                  patch.object(c,"bind", return_value=(
                    {"sample":"R001","evidence_sha256":"1"*64},(),b"",{})) as bind):
                selected, report = c.discover_pending(version, Path(temp), bundle,
                    snapshot, Path(temp)/"out", aliases=["R001","R002"], **kw)
                self.assertEqual(selected,[("R001",batch)])
                self.assertEqual(report["requested_aliases"],["R001","R002"])
                self.assertEqual(report["not_pending"],["R002"])
                self.assertEqual(report["unavailable"],{})
                self.assertEqual(find.call_args.args[2],{"R001":"1"*64})
                bind.assert_called_once_with(batch,version)
                for aliases in (["R001","R001"], ["H999"], ["r001"]):
                    with self.assertRaisesRegex(ValueError,"invalid diagnostic alias selection"):
                        c.discover_pending(version, Path(temp), bundle, snapshot,
                            Path(temp)/"out", aliases=aliases, **kw)
                find.assert_called_once()

    def test_discovery_respects_adopted_individual_and_batch_metric_resolutions(self):
        aliases = ("R001", "R002", "R003", "R004", "R005")
        version = {"identity": "a"*64, "source_commit": "b"*40, "cases": [
            {"canonical_alias": alias, "outcome": "success",
             "evidence_sha256": str(i)*64}
            for i, alias in enumerate(aliases, 1)]}
        snapshot = "c"*40
        records = [{"kind": "metric", "sample": alias, "tool": "ivanka", "metric": metric}
                   for alias in aliases
                   for metric in c.FAST_METRICS - {"retired_instructions"}]
        records.extend([
            {"kind": "resolution", "sample": "R001", "tool": "ivanka",
             "metric": "retired_instructions", "reason": "historical_unrecoverable"},
            {"kind": "resolution_batch", "metric": "retired_instructions",
             "reason": "not_applicable",
             "members": [{"sample": "R002", "tool": "ivanka"},
                         {"sample": "R003", "tool": "iva"}]},
            {"kind": "resolution", "sample": "R004", "tool": "ivanka",
             "metric": "retired_instructions", "reason": "irreducible_assembler_failure"},
            {"kind": "resolution", "sample": "R005", "tool": "ivanka",
             "metric": "likelihood", "reason": "not_applicable"},
        ])
        bundle = {"schema": c.BUNDLE_SCHEMA, "snapshot": snapshot,
                  "source": version["source_commit"], "identity": version["identity"],
                  "records": records}
        before = copy.deepcopy(bundle)
        self.assertEqual(set(c.missing_reports(version, bundle, snapshot,
                                              likelihood_only=False)), {"R003", "R004", "R005"})
        self.assertEqual(set(c.missing_reports(version, bundle, snapshot,
                                              likelihood_only=True)), set(aliases)-{"R005"})
        self.assertEqual(bundle, before)

    def test_registry_discovery_reuses_archived_manifest_without_writing(self):
        with TemporaryDirectory() as temp, \
             patch.object(c.vp, "canonical", return_value={"case-1": ("H001",)}):
            registry = Path(temp).resolve()
            image, source = "a"*64, "b"*40
            case = {"canonical_alias": "H001", "outcome": "success",
                    "evidence_sha256": "c"*64}
            version = {"identity": image, "source_commit": source}
            campaign = registry / "campaign" / "campaign.json"
            campaign.parent.mkdir()
            campaign.write_bytes(c.vp.encode({"candidate_image": image,
                "candidate_source_commit": source, "explicit_case_list": ["case-1"]}))
            spec = campaign.parent / "version-source.json"
            spec.write_bytes(c.vp.encode({"schema": c.vp.CORE_CAMPAIGN,
                "campaign_path": str(campaign), "campaign_sha256": c.vp.digest(campaign.read_bytes())}))
            pin = c.vp.digest(spec.read_bytes())
            request = c.vp.register("core-campaign", spec, pin, registry=registry)
            (registry / "ready").mkdir()
            (registry / "ready" / (request + ".json")).write_bytes(c.vp.encode([
                {**version, "cases": [{**case, "evidence_sha256": "d"*64}],
                 "other_attempts": [case]}]))
            wanted = {"H001": case["evidence_sha256"]}
            spec.unlink()
            with patch.object(c.vp, "_archive_source") as archive:
                candidates, errors = c.registry_candidates(version, registry, wanted)
                archive.assert_not_called()
            self.assertEqual(candidates, {"H001": {campaign.parent / "case-1" / "result"}})
            self.assertEqual(errors, [])
            self.assertFalse(spec.exists())
            campaign.unlink()
            candidates, errors = c.registry_candidates(version, registry, wanted)
            self.assertFalse(candidates)
            self.assertEqual(errors, [{"request": request, "stage": "campaign_manifest",
                                       "samples": ["H001"], "source_origin": "archive_only",
                                       "error": "registered campaign manifest unavailable"}])
            spec.write_bytes(b"{}")
            candidates, errors = c.registry_candidates(version, registry, wanted)
            self.assertFalse(candidates)
            self.assertEqual(errors[0]["stage"], "source_manifest")
            self.assertIn("digest differs", errors[0]["error"])

    def test_backfill_reuses_only_same_batch_and_mode(self):
        binding, report = self.fixture()
        kw = dict(aligner=None, aligner_sha="c"*64, aligner_version="test", scratch=None)
        with TemporaryDirectory() as temp:
            out = Path(temp)
            version = {"identity": binding["identity"]}
            batch = Path(binding["batch"])
            with patch.object(c, "calculate", return_value=report) as compute, \
                 patch.object(c, "bind", return_value=(binding, (), b"", {})):
                c.backfill(version, [("H001", batch)], out, **kw)
                compute.assert_called_once()
                c.backfill(version, [("H001", batch)], out, **kw)
                compute.assert_called_once()
                with self.assertRaisesRegex(ValueError, "different batch"):
                    c.backfill(version, [("H001", Path("/other"))], out, **kw)
                with self.assertRaisesRegex(ValueError, "report mode differs"):
                    c.backfill(version, [("H001", batch)], out, likelihood_only=True, **kw)

    def test_likelihood_cli_does_not_require_clipping_arguments(self):
        args = ["--snapshot-repository", "/repo", "--snapshot", "a"*40,
                "--identity", "b"*64, "--out", "/out", "--batch", "/arm"]
        a = c.parse_args(args + ["--likelihood-only"])
        self.assertTrue(a.likelihood_only)
        self.assertIsNone(a.aligner)
        self.assertEqual(a.batch, [Path("/arm")])
        with self.assertRaises(SystemExit):
            c.parse_args(args)
        with self.assertRaises(SystemExit):
            c.parse_args(args + ["--campaign", "/campaign", "--likelihood-only"])
        registry = args[:-2] + ["--registry", "/registry", "--likelihood-only"]
        with self.assertRaises(SystemExit):
            c.parse_args(registry)
        discovered = c.parse_args(registry + ["--existing-root", "/evidence"])
        self.assertEqual(discovered.registry, Path("/registry"))
        self.assertEqual(discovered.existing_root, Path("/evidence"))
        scoped = c.parse_args(registry + ["--existing-root", "/evidence",
                                         "--aliases", "R001", "R002"])
        self.assertEqual(scoped.aliases, ["R001", "R002"])
        with self.assertRaises(SystemExit):
            c.parse_args(args + ["--likelihood-only", "--aliases", "R001"])
        with self.assertRaises(SystemExit):
            c.parse_args(args + ["--existing-root", "/evidence", "--likelihood-only"])

    def test_backfill_rejects_wrong_sample_before_writing(self):
        binding, report = self.fixture()
        kw = dict(aligner=None, aligner_sha="c"*64, aligner_version="test", scratch=None)
        with TemporaryDirectory() as temp:
            out = Path(temp)
            version = {"identity": binding["identity"]}
            batch = Path(binding["batch"])
            with patch.object(c, "calculate", return_value=report), \
                 patch.object(c, "records") as validate:
                with self.assertRaisesRegex(ValueError, "candidate alias differs"):
                    c.backfill(version, [("H002", batch)], out, **kw)
                validate.assert_not_called()
                self.assertFalse((out / "H002.json").exists())
                (out / "H002.json").write_text(json.dumps(report))
                with self.assertRaisesRegex(ValueError, "different batch"):
                    c.backfill(version, [("H002", batch)], out, **kw)
                validate.assert_not_called()

    def test_publication_requires_unique_successful_original_case(self):
        row = {"cohort": "synthetic", "canonical_alias": "H001", "outcome": "success"}
        self.assertEqual(c.published_case({"cases": [row]}, "H001"), row)
        for cases in ([], [row,row], [{**row,"outcome":"failure"}],
                      [{**row,"input_variant":True}]):
            with self.subTest(cases=cases), self.assertRaises(ValueError):
                c.published_case({"cases":cases}, "H001")

    def test_replacement_case_is_the_exact_signed_input_variant(self):
        fp = "f"*64
        base = {"cohort": "synthetic", "outcome": "success", "evidence_sha256": "e"*64}
        cases = [{**base, "canonical_alias": "H001", "input_sha256": "a"*64},
                 {**base, "canonical_alias": "H001-" + fp[:16], "input_sha256": fp,
                  "input_variant": fp, "evidence_sha256": "d"*64}]
        self.assertEqual(c.published_case({"cases": cases}, "H001")["input_sha256"], "a"*64)
        self.assertEqual(c.published_case({"cases": cases}, "H001", variant=fp)["evidence_sha256"],
                         "d"*64)
        with self.assertRaisesRegex(ValueError, "no unique successful"):
            c.published_case({"cases": cases}, "H001", variant="9"*64)
        renamed = [cases[0], {**cases[1], "canonical_alias": "H002-" + fp[:16]}]
        with self.assertRaisesRegex(ValueError, "no unique successful"):
            c.published_case({"cases": renamed}, "H001", variant=fp)

    def test_calibration_source_only_for_registered_core_calibration(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            batch = root / "case" / "result"
            batch.mkdir(parents=True)
            self.assertIsNone(c.calibration_spec(batch))
            spec = {"schema": "ivanka.assembler-bench.core-campaign-source.v1"}
            (root / "version-source.json").write_text(json.dumps(spec))
            self.assertIsNone(c.calibration_spec(batch))
            spec = {"schema": c.vp.CORE_CALIBRATION, "campaign_path": str(root / "campaign.json"),
                    "campaign_sha256": "a"*64, "plan_path": "/plan.json",
                    "plan_sha256": "b"*64}
            (root / "version-source.json").write_text(json.dumps(spec))
            self.assertEqual(c.calibration_spec(batch), spec)
            (root / "version-source.json").write_text(json.dumps(
                {**spec, "campaign_path": "/elsewhere/campaign.json"}))
            with self.assertRaisesRegex(ValueError, "invalid core calibration source"):
                c.calibration_spec(batch)

    def test_retained_replacement_rebinds_its_calibration_input(self):
        binding = {"batch": "/arm", "calibration": {"case_id": "other", "plan_path": "/p",
                                                    "plan_sha256": "b"*64}}
        version = {"identity": "a"*64, "source_commit": "c"*40, "kind": "image",
                   "container_image_id": "a"*64, "tool": "ivanka"}
        retained = {"case": json.dumps({"result": {}, "case_id": "amp-s000-bg180"}),
                    "seal": "{}", "uncovered": ""}
        with self.assertRaisesRegex(ValueError, "retained calibration case differs"):
            c.bind_retained(version, binding, retained)
        with self.assertRaisesRegex(ValueError, "no historical reports"):
            c.bind_historical(version, {"binding": binding, "historical_source": {
                "prior_bundle": "/b", "prior_bundle_sha256": "", "prior_report": "/r",
                "prior_report_sha256": "", "uncovered": ""}})


if __name__ == "__main__":
    unittest.main()
