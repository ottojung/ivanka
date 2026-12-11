"""Source-bound physical raw alignment jobs; no benchmark execution."""
import csv
import hashlib
import json
from pathlib import Path

from benchmarks.compressed_tables import logical_digest, TableError
from benchmarks.uncovered_scoring import physical_panel
from . import run_storage, mixture_publication as old
from .current_exact import key, TOOLS
from .current_inputs import PANEL, PHYSICAL_MANIFEST, physical_pairs, real_arm
from .version_publication import pinned

ROOT = Path("/workspace/micall-frozen-seven-20261117")
DATA = Path("/workspace/denovo-example-io-1")
HXB2 = Path(__file__).resolve().parents[1]/"expanded/references/K03455.1.fasta"
PX = old.PX
require = old.require


class Capture:
    """Reuse the existing source-authenticating physical arm reader."""

    def __init__(self):
        self.folder = None

    def attach(self, cohort, case, tool, image, reads, final, expected, **kwargs):
        require(cohort == "real" and self.folder is None, "duplicate physical raw source")
        self.folder = Path(final).parent
        return {}, None


def fingerprint(reads):
    return hashlib.sha256((reads["R1"]+reads["R2"]).encode()).hexdigest()


def base_job(row, run, tool, case, pair, core, extended, panel, *, site=None):
    alias = row["alias"]
    reads = dict(zip(("R1","R2"), (p["sha256"] for p in pair), strict=True))
    fp = fingerprint(reads)
    covered_score = row["diagnostics"][tool]["covered_alignment_score"]
    if tool in TOOLS:
        ev = row["unmapped_to_covered_evidence"][tool]
        image, covered = ev["image_sha256"], ev["conseq_sha256"]
        require(ev["input_sha256"]==fp and
                image==run["micall_fork_provenance"]["images"][tool]["image_sha256"],
                "physical core input or image differs")
        reg = core[key("real",case,tool)]
        require(reg["source"]=={"image_sha256":image,"conseq_sha256":covered,
                                "read_sha256":list(reads.values())},
                "physical core registry source differs")
        capture = Capture()
        arm = real_arm(ROOT/"phase-real198",tool,case,image,pair,
                       ROOT/"phase-real198-memory-retries",capture)
        require(arm and arm["status"]=="success" and arm["score"]==covered_score
                and capture.folder is not None,"physical checkpoint score differs")
        folder = capture.folder
        outputs = arm["metrics"]["outputs"]
        require(outputs["conseq.csv"]["sha256"]==covered,"physical checkpoint output differs")
        pins = {"checkpoint_pins":{name:outputs[name]["sha256"]
                for name in ("unstitched_contigs.csv","unstitched_contigs.fasta")
                if name in outputs}}
    else:
        ev = row["measurement_evidence"][tool]
        image,covered = ev["image_sha256"],ev["output_sha256"]
        require(ev["input_sha256"]==reads,"physical PX input differs")
        reg = extended["real:"+alias+":"+tool]
        source = reg["source"]
        require(source["image_sha256"]==image and source["covered_sha256"]==covered
                and source["reads"]==reads,"physical PX registry source differs")
        if "legacy_pilot" in source:
            require(site is not None,"legacy raw pilot requires signed evidence")
            folder=old.legacy_raw_folder(site,source)
            pins={}
        else:
            receipt = PX/"receipts"/(tool+"-physical-PX-"+alias+".json")
            pinned(receipt,source["receipt_file_sha256"])
            folder = PX/"outputs"/(tool+"-PX-"+alias)
            pins = {"receipt_sha256":source["receipt_file_sha256"], "indexed_source":source}
    require(reg["rescore"]["covered"]["score"]==covered_score
            and reg["rescore"]["covered"]["output_sha256"]==covered
            and reg["rescore"]["uncovered"]["score"]==row["score"][tool],
            "physical rescore binding differs")
    binding = {"alias":alias,"tool":tool,"image_sha256":image,
               "input_sha256":fp,"covered_sha256":covered}
    return old.base_key(alias,tool,image,covered),binding,folder,None,None,{"panel":panel,**pins}


def archive_jobs(site, reads_by_alias, panel):
    evidence = json.loads((Path(site)/"data/assembler-evidence.json").read_bytes())
    for assembler in evidence["assemblers"]:
        tool = assembler["id"]
        if tool=="micall-remap":
            continue
        for v in assembler.get("previous_versions",[]):
            image = v["image_sha256"]
            archive = PX/"versions"/tool/image
            cases = [c for c in v.get("cases",[]) if c["cohort"]=="real"
                     and c["outcome"]=="success"]
            if not cases:
                continue
            try:
                require(old.matches_archive_snapshot(
                        pinned(archive/"measured-cases.json",v["measured_cases_sha256"]),v["cases"]),
                        "physical historical case snapshot differs")
                index = pinned(archive/"receipts/index.json",v["archive_index_sha256"])["entries"]
            except (OSError,ValueError,KeyError,TypeError) as exc:
                print("RAW_PHYSICAL_ARCHIVE_UNAVAILABLE",tool,image,str(exc)[:120],flush=True)
                continue
            for c in cases:
                alias = c["canonical_alias"]
                try:
                    reads = reads_by_alias[alias]
                    covered = c["output_sha256"]
                    name = tool+"-physical-PX-"+alias
                    receipt = pinned(archive/"receipts"/(name+".json"),index[name])
                    require(receipt["image_sha256"]==image and receipt["input_sha256"]==reads==c["input_sha256"]
                            and receipt["output_sha256"]==covered and receipt["outcome"]=="success"
                            and receipt["tool_id"]==tool and receipt["source_commit"]==v["source_commit"],
                            "physical historical receipt binding differs")
                    folder = archive/"outputs"/(tool+"-PX-"+alias)
                    binding = {"alias":alias,"tool":tool,"image_sha256":image,
                               "input_sha256":fingerprint(reads),"covered_sha256":covered}
                    yield old.base_key(alias,tool,image,covered),binding,folder,None,None,{
                        "receipt_sha256":index[name],"panel":panel}
                except (OSError,ValueError,KeyError,TypeError,TableError) as exc:
                    print("RAW_PHYSICAL_ARCHIVE_UNAVAILABLE",tool,alias,str(exc)[:120],flush=True)


def jobs(site, core, extended):
    require(logical_digest(DATA/"manifest.tsv")[0]==PHYSICAL_MANIFEST,
            "physical raw cohort manifest differs")
    with (DATA/"manifest.tsv").open(newline="") as stream:
        names = sorted(x["sample"] for x in csv.DictReader(stream,delimiter="\t"))
    pairs = physical_pairs(ROOT/"physical-input-pairs-witness.json",
                           ROOT/"physical198-input-attestation.json")
    require(len(names)==198 and set(names)==set(pairs),"physical raw cohort roster differs")
    by_alias = {f"R{i:03d}":name for i,name in enumerate(names,1)}
    reads_by_alias = {a:dict(zip(("R1","R2"),(p["sha256"] for p in pairs[n]),strict=True))
                      for a,n in by_alias.items()}
    panel = physical_panel(ROOT/"ivanka/micall/projects.json",HXB2,PANEL)
    run = next(r for r in run_storage.read(site)["runs"] if r["cohort"]=="real")
    for row in run["samples"]:
        alias = row["alias"]
        case = by_alias[alias]
        for tool in run["tools"]:
            if tool=="micall-remap" or tool in row.get("failures",[]):
                continue
            if row.get("diagnostics",{}).get(tool,{}).get("covered_alignment_score") is None:
                continue
            try:
                yield base_job(row,run,tool,case,pairs[case],core,extended,panel,site=site)
            except (OSError,ValueError,TypeError,KeyError,TableError) as exc:
                print("RAW_PHYSICAL_SOURCE_UNAVAILABLE",alias,tool,str(exc)[:120],flush=True)
    yield from archive_jobs(site,reads_by_alias,panel)
