"""Read-only original-seven archived read metrics, bound to frozen receipts.

Only public aliases select cases. The original FASTQ paths and source case
identifiers are never emitted. No reconstruction, scoring with truth, or
modification of archived files is performed by the metric evaluator.
"""
import argparse
from contextlib import contextmanager
from dataclasses import asdict
import hashlib
import json
import os
from pathlib import Path

from benchmarks import read_metrics_oracle as oracle
from benchmarks import snv_q15_fastq, uncovered_consensus
from benchmarks.expanded.p1_full464_controller import PINS
from . import current_inputs as real
from . import current_inputs_v6 as synthetic
from . import read_metrics_sidecar as px
from . import resource_retry
from .current_exact import binding, key
from .current_runs import fork_provenance

SCHEMA = "ivanka.read-metrics-core-archive.v1"
BATCH_SCHEMA = "ivanka.read-metrics-core-archive-batch.v1"
METHOD = "core-archived-stage-v1"


def require(condition, message):
    if not condition:
        raise ValueError(message)


# While a registry is being verified, each file is hashed once. A digest is
# reused only while the file keeps the same device, inode, size, change time
# and modification time, so any rewrite during the pass is hashed again.
_MEMO = None


@contextmanager
def digest_memo():
    """Hash each unchanged file once for the duration of the block."""
    global _MEMO
    outer = _MEMO
    if outer is None:
        _MEMO = {}
    try:
        yield
    finally:
        _MEMO = outer


def _stat_key(path):
    info = os.stat(path, follow_symlinks=False)
    return (os.path.realpath(path), info.st_dev, info.st_ino, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def sha(path):
    if _MEMO is None:
        return px.sha(path)
    before = _stat_key(path)
    digest = _MEMO.get(before)
    if digest is None:
        digest = px.sha(path)
        if _stat_key(path) == before:
            _MEMO[before] = digest
    return digest


def load(path):
    return json.loads(Path(path).read_bytes())


def code_identity():
    from . import remap_runner, remap_guarded_exec, remap_cohort_publication
    from . import remap_pilot_controller, remap_diagnostic, uncovered_extended
    modules = (oracle, snv_q15_fastq, uncovered_consensus, real, synthetic,
               resource_retry, px, remap_runner, remap_guarded_exec,
               remap_cohort_publication, remap_pilot_controller,
               remap_diagnostic, uncovered_extended)
    return {m.__name__: sha(m.__file__) for m in modules} | {
        "core_archive": sha(__file__),
    }


def contained_file(root, relative):
    root = Path(root)
    p = root / relative
    require(not Path(relative).is_absolute() and ".." not in Path(relative).parts
            and p.resolve() == p.absolute() and p.is_file(),
            "unsafe or missing archived source file")
    return p


# One already-adopted historical remap run predates the canonical attempts
# layout. Match the exact independently published receipt and copied plan.
LEGACY_REMAP_R001 = Path("/workspace/YCFluvWKhAem0xYTtXHk3v-r001-remap015ycf-attempt")
LEGACY_REMAP_RECEIPT = "5672e4984bca3a394be1baa2a130211a084905a86aa6a67f98e823dcf21185de"
LEGACY_REMAP_PLAN = "bbd995f4bd7e62af127d73188e09eafe4ce2182539a33ff1bed2963ae56bc61a"


def remap_attempt_folder(root, alias, cohort, receipt_path, covered):
    folder = covered.parent
    require(folder.resolve()==folder and folder.is_dir(),
            "unsafe remap attempt folder")
    if folder.parent == root/"attempts":
        return folder
    require(alias=="R001" and cohort=="real" and folder==LEGACY_REMAP_R001,
            "remap output is outside the canonical attempt root")
    adopted_plan=contained_file(root,"attempts/remap015ycf/plan.json")
    original_plan=contained_file(folder,"plan.json")
    original_receipt=contained_file(folder,"receipt.json")
    require(sha(receipt_path)==LEGACY_REMAP_RECEIPT
            and sha(original_receipt)==LEGACY_REMAP_RECEIPT
            and sha(original_plan)==LEGACY_REMAP_PLAN
            and sha(adopted_plan)==LEGACY_REMAP_PLAN
            and original_receipt.read_bytes()==receipt_path.read_bytes()
            and original_plan.read_bytes()==adopted_plan.read_bytes(),
            "historical adopted remap evidence differs")
    return folder


def read_stage(path, expected, *, uncovered):
    """Read exactly the pinned table bytes, never choose the best copy."""
    raw = Path(path).read_bytes()
    require(hashlib.sha256(raw).hexdigest() == expected,
            "archived stage bytes differ from execution pin")
    rows = uncovered_consensus.whole_seed_rows(raw, uncovered=uncovered)
    return [seq for _, seq in rows.values()]


def select_pinned_table(folder, name, expected):
    """Identify a retained copy by digest, not by its metric or contents."""
    candidates = []
    for relative in (name, "scratch/"+name):
        path = Path(folder)/relative
        if path.exists() or path.is_symlink():
            path = contained_file(folder,relative)
            if sha(path) == expected:
                candidates.append(path)
    if not candidates:
        return None
    return candidates[0]


def stage_result(pairs, cfg, covered, covered_pin, uncovered=None,
                 uncovered_pin=None, uncovered_kind=None):
    """Every stage is independently evaluated on the identical input sample."""
    covered_seqs = read_stage(covered,covered_pin,uncovered=False)
    stages = {"covered":{"status":"measured","source_sha256":{"conseq.csv":covered_pin},
                         "provenance":"execution_pinned",
                         "report":oracle.evaluate(covered_seqs,pairs,cfg)},
              "uncovered":{"status":"unavailable","source_sha256":{},
                           "provenance":"no_verified_retained_stage","report":None}}
    if uncovered is not None:
        require(uncovered_kind in ("execution_pinned","retained_sibling_snapshot"),
                "unsupported uncovered provenance")
        seqs = read_stage(uncovered,uncovered_pin,uncovered=True)
        stages["uncovered"] = {
            "status":"measured","source_sha256":{"conseq_all.csv":uncovered_pin},
            "provenance":uncovered_kind,"report":oracle.evaluate(seqs,pairs,cfg)}
    return stages


class CoreArchive:
    def __init__(self, *, real_root, real_data, real_runner, retries,
                 synthetic_root, synthetic_data, synthetic_runner,
                 images, attestation, physical_witness, physical_attestation,
                 uncovered_registry=None, uncovered_sha256=None,
                 remap_root=None, extended_registry=None, extended_sha256=None):
        self.real_root, self.real_data = (Path(p).resolve() for p in (real_root,real_data))
        self.synthetic_root, self.synthetic_data = (Path(p).resolve() for p in
                                                   (synthetic_root,synthetic_data))
        self.real_runner, self.synthetic_runner = Path(real_runner),Path(synthetic_runner)
        self.retries = Path(retries).resolve() if retries else None
        self.attestation = Path(attestation)
        self.image_path = Path(images)
        self.images = load(images)
        self.physical_witness, self.physical_attestation = (
            Path(physical_witness),Path(physical_attestation))
        self.fork = fork_provenance(attestation,self.images)
        self.real_manifest = real.freeze(self.real_root,real.REAL_SCHEMA,
                                         self.images,attestation,self.real_runner)
        require(self.real_manifest is not None
                and self.real_manifest["source_manifest_sha256"] == real.PHYSICAL_MANIFEST
                and sha(self.real_data/"manifest.tsv") == real.PHYSICAL_MANIFEST,
                "physical cohort manifest differs")
        self.real_pairs = real.physical_pairs(physical_witness,physical_attestation)
        from .real_public import sample_aliases
        self.real_aliases = {alias:case for case,alias in sample_aliases(self.real_data).items()}
        require(len(self.real_aliases)==198
                and set(self.real_aliases.values()) == set(self.real_pairs),
                "physical cohort witness identities differ")
        self.cohort = synthetic.attest(self.synthetic_root,self.synthetic_data,
                                      self.images,attestation,self.synthetic_runner)
        self.synthetic_aliases = {
            f"H{i:03d}":entry for i,entry in enumerate(
                sorted(self.cohort["cases"],key=lambda c:c["id"]),1)}
        self.frozen_path = self.synthetic_root/"results.jsonl"
        self.frozen_sha = PINS["phase-synthetic464/results.jsonl"]
        require(sha(self.frozen_path)==self.frozen_sha,
                "frozen original synthetic result matrix changed")
        self.frozen = {r["id"]:r for r in map(json.loads,self.frozen_path.read_text().splitlines())}
        require(len(self.frozen)==464,"unexpected frozen synthetic result roster")
        require(bool(uncovered_registry)==bool(uncovered_sha256),
                "uncovered registry and digest must be supplied together")
        self.registry_path = Path(uncovered_registry) if uncovered_registry else None
        self.registry_sha = uncovered_sha256
        self.registry = {}
        if self.registry_path:
            require(sha(self.registry_path)==uncovered_sha256,
                    "uncovered registry pin differs")
            from .uncovered_publication import SCHEMA as REGISTRY_SCHEMA
            registry = load(self.registry_path)
            require(registry["schema"]==REGISTRY_SCHEMA
                    and registry["method"]==uncovered_consensus.METHOD
                    and registry["low_coverage_method"]==uncovered_consensus.LOW_COVERAGE_METHOD,
                    "uncovered registry method differs")
            self.registry = registry["entries"]
        self.remap_root = Path(remap_root).resolve() if remap_root else None
        require(bool(extended_registry)==bool(extended_sha256),
                "extended registry and digest must be supplied together")
        self.extended_path = Path(extended_registry) if extended_registry else None
        self.extended_sha = extended_sha256
        self.extended = {}
        if self.extended_path:
            from .uncovered_extended import SCHEMA as EXTENDED_SCHEMA
            require(sha(self.extended_path)==extended_sha256,"extended registry pin differs")
            extended = load(self.extended_path)
            require(extended["schema"]==EXTENDED_SCHEMA
                    and extended["method"]==uncovered_consensus.METHOD
                    and extended["low_coverage_method"]==uncovered_consensus.LOW_COVERAGE_METHOD,
                    "extended registry method differs")
            self.extended = extended["entries"]
        self.global_pins = self._global_pins()

    def _global_pins(self):
        return {"images":sha(self.image_path),"image_attestation":sha(self.attestation),
                "physical_witness":sha(self.physical_witness),
                "physical_attestation":sha(self.physical_attestation),
                "physical_data_manifest":sha(self.real_data/"manifest.tsv"),
                "physical_run_manifest":sha(self.real_root/"run_manifest.json"),
                "synthetic_data_manifest":sha(self.synthetic_data/"cohort.json"),
                "synthetic_run_manifest":sha(self.synthetic_root/"run_manifest.json"),
                "synthetic_matrix":sha(self.frozen_path),
                "uncovered_registry":sha(self.registry_path) if self.registry_path else None,
                "extended_registry":sha(self.extended_path) if self.extended_path else None}

    def _physical(self, alias, tool):
        case = self.real_aliases[alias]
        pair = self.real_pairs[case]
        image = self.images[tool]
        require(real.physical_tool_allowed(tool,self.real_manifest),"unknown original physical tool")
        # Reuse the same canonical checkpoint and retry validation as publication.
        arm = real.real_arm(self.real_root,tool,case,image,pair,self.retries)
        require(arm is not None and arm["status"]=="success",
                "no successful authenticated physical arm")
        cp = self.real_root/tool/"checkpoints"/(hashlib.sha256(case.encode()).hexdigest()+".json")
        require(cp.resolve()==cp,"unsafe checkpoint path")
        raw,recovery = resource_retry.select(load(cp),cp,self.retries,tool,case,image)
        receipt = self.retries/tool/"checkpoints"/cp.name if recovery else cp
        folder = Path(raw["arm"]["artifact_dir"])
        outputs = raw["arm"]["metrics"]["outputs"]
        covered_pin = outputs["conseq.csv"]["sha256"]
        covered = contained_file(folder,"conseq.csv")
        uncovered_pin = outputs.get("conseq_all.csv",{}).get("sha256")
        uncovered = (select_pinned_table(folder,"conseq_all.csv",uncovered_pin)
                     if uncovered_pin else None)
        # If a table exists but does not match its execution pin, fail closed.
        if uncovered_pin and uncovered is None and any((folder/p).exists()
                for p in ("conseq_all.csv","scratch/conseq_all.csv")):
            raise ValueError("physical uncovered artifact differs from checkpoint")
        reads = {m:item["sha256"] for m,item in zip(("R1","R2"),pair,strict=True)}
        paths = []
        for mate in ("R1","R2"):
            candidates = list((self.real_data/"samples"/case).glob("*_"+mate+"_001.fastq.gz"))
            require(len(candidates)==1,"physical mate is missing or ambiguous")
            paths.append(contained_file(self.real_data,candidates[0].relative_to(self.real_data)))
        evidence = {"kind":"physical_checkpoint","original_checkpoint_sha256":sha(cp),
                    "retry":recovery,"covered_score":arm["score"],
                    "source_commit":self.fork["images"][tool]["source_commit"]}
        source = px.source_binding("real",alias,tool,image,reads,covered_pin,sha(receipt))
        return source,evidence,paths,covered,uncovered,uncovered_pin,"execution_pinned"

    def _synthetic(self, alias, tool):
        entry = self.synthetic_aliases[alias]
        case = entry["id"]
        image = self.images[tool]
        truth = synthetic.case_sources(self.synthetic_data,entry)
        folder = self.synthetic_root/case/tool
        record = synthetic.verified_arm(folder,tool,image,truth)
        require(record is not None and record["status"]=="success",
                "no successful authenticated synthetic arm")
        require(record==self.frozen[case]["results"][tool],
                "synthetic execution differs from frozen result")
        receipt = contained_file(folder,"execution.json")
        final = record["final_dominant"]
        covered_pin = final["conseq_csv_sha256"]
        covered = contained_file(folder,final["source_output"])
        reads = {m:entry["sha256"]["reads/"+m+".fastq.gz"] for m in ("R1","R2")}
        paths = [contained_file(self.synthetic_data/case,"reads/"+m+".fastq.gz")
                 for m in ("R1","R2")]
        evidence = {"kind":"frozen_synthetic_execution","matrix_sha256":self.frozen_sha,
                    "covered_score":record["score"],
                    "source_commit":self.fork["images"][tool]["source_commit"]}
        source = px.source_binding("synthetic",alias,tool,image,reads,covered_pin,sha(receipt))
        # The historical synthetic execution did not pin conseq_all.csv.
        # A separately authenticated readback is a retained sibling snapshot,
        # never retroactively an execution seal.
        uncovered = uncovered_pin = None
        entry = self.registry.get(key("synthetic",case,tool))
        if entry:
            archive = entry["archive_provenance"]
            rescore = entry["rescore"]
            require(entry["source"]==binding(image,list(reads.values()),covered_pin)
                    and archive["kind"]=="retained_sibling_snapshot"
                    and archive["execution_sha256"]==sha(receipt)
                    and archive["matrix_sha256"]==self.frozen_sha
                    and rescore["covered"]["output_sha256"]==covered_pin,
                    "synthetic uncovered readback differs from source")
            uncovered_pin = rescore["uncovered"]["output_sha256"]
            uncovered = select_pinned_table(folder,"conseq_all.csv",uncovered_pin)
            if uncovered is None and any((folder/p).exists()
                    for p in ("conseq_all.csv","scratch/conseq_all.csv")):
                raise ValueError("synthetic uncovered artifact differs from readback")
            evidence["uncovered_registry_sha256"] = self.registry_sha
        return source,evidence,paths,covered,uncovered,uncovered_pin,"retained_sibling_snapshot"

    def _remap(self,alias):
        from . import remap_runner as runner
        from . import remap_guarded_exec as gexec
        from . import remap_cohort_publication as publication
        from . import remap_pilot_controller as ctl
        from . import remap_diagnostic as display
        require(self.remap_root is not None,"remap source root not configured")
        root = self.remap_root/"remap"
        receipt_path = contained_file(root,"receipts/"+alias+".json")
        receipt = load(receipt_path)
        cohort = "real" if alias in self.real_aliases else "synthetic"
        require(receipt["alias"]==alias and receipt["cohort"]==cohort
                and receipt["status"]=="measured"
                and receipt["image"]["id"]==runner.IMAGE_ID
                and receipt["source"]["commit"]==runner.SOURCE_COMMIT
                and receipt["invocation"]==runner.INVOCATION,
                "remap receipt is not an authenticated measured arm")
        rows = runner.build_rows([receipt],run_id=receipt["run_id"],cohort=cohort)
        display.validate_rows(rows)
        covered = Path(receipt["outputs"]["final_max_path_retained"])
        folder = remap_attempt_folder(root,alias,cohort,receipt_path,covered)
        require(covered==contained_file(folder,"conseq.csv"),
                "remap covered path is not canonical")
        local = contained_file(folder,"receipt.json")
        require(local.read_bytes()==receipt_path.read_bytes(),"remap receipt copies differ")
        plan_path = contained_file(folder,"plan.json")
        plan = load(plan_path)
        ctl._require_frozen_image(plan)
        require(plan["run_id"]==receipt["run_id"] and plan["attempt_id"]==receipt["attempt_id"]
                and plan["argv_sha256"]==receipt["argv_sha256"]
                and plan["inputs"]==receipt["inputs"]
                and plan["image"]==receipt["image"]
                and plan["source"]==receipt["source"]
                and plan["reference"]==receipt["reference"]
                and plan["guard"]==receipt["guard_bounds"],
                "remap plan differs from terminal receipt")
        manifest = gexec.load_original_input_manifest()
        publication.verify_original_case_binding(receipt,plan,publication._original_index(manifest))
        ctl.require_independent_attested_mapping(ctl.attested_input_mapping([plan]),rows)
        reads = receipt["inputs"]["read_sha256"]
        if cohort=="real":
            case = self.real_aliases[alias]
            pair = self.real_pairs[case]
            expected = {m:item["sha256"] for m,item in zip(("R1","R2"),pair,strict=True)}
            paths = []
            for mate in ("R1","R2"):
                candidates = list((self.real_data/"samples"/case).glob("*_"+mate+"_001.fastq.gz"))
                require(len(candidates)==1,"physical mate is missing or ambiguous")
                paths.append(contained_file(self.real_data,candidates[0].relative_to(self.real_data)))
        else:
            entry = self.synthetic_aliases[alias]
            expected = {m:entry["sha256"]["reads/"+m+".fastq.gz"] for m in ("R1","R2")}
            paths = [contained_file(self.synthetic_data/entry["id"],"reads/"+m+".fastq.gz")
                     for m in ("R1","R2")]
        require(reads==expected,"remap reads differ from original cohort")
        covered_pin = receipt["outputs"]["conseq_csv_sha256"]
        source = px.source_binding(cohort,alias,runner.TOOL_ID,runner.IMAGE_ID,
                                   reads,covered_pin,sha(receipt_path))
        evidence = {"kind":"remap_receipt","receipt_sha256":receipt["receipt_sha256"],
                    "plan_sha256":sha(plan_path),"covered_score":receipt["score"],
                    "source_commit":runner.SOURCE_COMMIT,
                    "original_input_manifest_sha256":manifest["manifest_sha256"]}
        from .uncovered_extended import seal_digest, token
        seal_pin = seal_digest(folder,source)
        if (folder/"terminal_evidence.json").is_file():
            evidence["terminal_seal_sha256"] = sha(folder/"terminal_evidence.json")
        receipt_pin = receipt["outputs"].get("conseq_all_csv_sha256")
        require(not seal_pin or not receipt_pin or seal_pin==receipt_pin,
                "remap uncovered seal and receipt disagree")
        uncovered_pin = seal_pin or receipt_pin
        kind = "execution_pinned"
        if not uncovered_pin:
            entry = self.extended.get(token(cohort,alias,runner.TOOL_ID))
            if entry:
                require(entry["source"]==source
                        and entry["archive_provenance"]=="retained_sibling_snapshot"
                        and entry["rescore"]["covered"]["output_sha256"]==covered_pin,
                        "extended remap readback differs from source")
                uncovered_pin = entry["rescore"]["uncovered"]["output_sha256"]
                kind = "retained_sibling_snapshot"
                evidence["uncovered_registry_sha256"] = self.extended_sha
        uncovered = select_pinned_table(folder,"conseq_all.csv",uncovered_pin) if uncovered_pin else None
        if uncovered_pin and uncovered is None and any((folder/p).exists()
                for p in ("conseq_all.csv","scratch/conseq_all.csv")):
            raise ValueError("remap uncovered artifact differs from source")
        return source,evidence,paths,covered,uncovered,uncovered_pin,kind

    def sources(self,alias,tool):
        if tool=="micall-remap" and alias in (self.real_aliases.keys()|self.synthetic_aliases.keys()):
            return self._remap(alias)
        require(tool in self.images,"unknown original assembler")
        if alias in self.real_aliases:
            return self._physical(alias,tool)
        if alias in self.synthetic_aliases:
            return self._synthetic(alias,tool)
        raise ValueError("unknown canonical alias")

    def collect_many(self, alias, tools, cfg=oracle.Config()):
        """Collect one case's arms from one bounded original-pair sample.

        The complete source identity of every arm is checked before and
        after evaluation. Results are not returned if any source changed.
        No read sequences or sample cache escape this call.
        """
        tools = tuple(tools)
        require(bool(tools) and len(tools) == len(set(tools)),
                "empty or duplicate archived assembler roster")
        require(len(tools) <= len(self.images) + 1,
                "archived assembler roster exceeds bounded tool count")
        sources = {tool: self.sources(alias, tool) for tool in tools}
        first = sources[tools[0]]
        paths = first[2]
        pins = {"R1": sha(paths[0]), "R2": sha(paths[1])}
        for tool, (source, _, mates, _, _, _, _) in sources.items():
            require(source["tool"] == tool and source["alias"] == alias
                    and source["cohort"] == first[0]["cohort"]
                    and mates == paths and source["reads"] == pins,
                    "archive arms do not share the exact original input")
        require(self._global_pins() == self.global_pins,
                "archive global pins changed before evaluation")
        implementation = code_identity()
        pairs, total = oracle.original_pair_sample(*paths, cfg.max_pairs)
        reports = {}
        for tool, (source, evidence, _, covered, uncovered, uncovered_pin, kind) in sources.items():
            stages = stage_result(pairs, cfg, covered, source["covered_sha256"],
                                  uncovered, uncovered_pin, kind)
            reports[tool] = {
                "schema": SCHEMA, "method": METHOD, "source": source,
                "archive": evidence, "global_pins": self.global_pins,
                "implementation": implementation, "config": asdict(cfg),
                "sampling": {"method": "bottom-k", "original_pair_count": total,
                             "sampled_pairs": len(pairs)}, "stages": stages}
        for tool, bound in sources.items():
            source, _, _, covered, uncovered, uncovered_pin, _ = bound
            require(self.sources(alias, tool) == bound
                    and sha(covered) == source["covered_sha256"]
                    and (uncovered is None or sha(uncovered) == uncovered_pin),
                    "archive arm changed during grouped evaluation")
        require(self._global_pins() == self.global_pins
                and pins == {"R1": sha(paths[0]), "R2": sha(paths[1])}
                and code_identity() == implementation,
                "archive inputs changed during grouped evaluation")
        return reports

    def collect(self, alias, tool, cfg=oracle.Config()):
        return self.collect_many(alias, (tool,), cfg)[tool]


def arguments(parser):
    for name in ("real-root","real-data","real-runner","synthetic-root",
                 "synthetic-data","synthetic-runner","images","attestation",
                 "physical-witness","physical-attestation"):
        parser.add_argument("--"+name,type=Path,required=True)
    parser.add_argument("--retries",type=Path)
    parser.add_argument("--uncovered-registry",type=Path)
    parser.add_argument("--uncovered-sha256")
    parser.add_argument("--remap-root",type=Path)
    parser.add_argument("--extended-registry",type=Path)
    parser.add_argument("--extended-sha256")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    arguments(parser)
    parser.add_argument("--alias",required=True)
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--tool")
    choice.add_argument("--tools", help="comma-separated distinct tools for one original case")
    parser.add_argument("--out",type=Path,required=True)
    args = vars(parser.parse_args())
    alias,tool,tools,out = (args.pop(k) for k in ("alias","tool","tools","out"))
    archive = CoreArchive(**args)
    for root in (archive.real_root,archive.real_data,archive.synthetic_root,
                 archive.synthetic_data,archive.retries,archive.remap_root):
        if root and out.resolve().is_relative_to(root):
            raise ValueError("sidecar must be outside original roots")
    if tools is None:
        report = archive.collect(alias, tool)
    else:
        names = tools.split(",")
        reports = archive.collect_many(alias, names)
        report = {"schema": BATCH_SCHEMA, "alias": alias,
                  "tools": names, "reports": [reports[t] for t in names]}
    with out.open("x") as stream:
        json.dump(report,stream,sort_keys=True,allow_nan=False)
        stream.write("\n")


if __name__ == "__main__":
    main()
