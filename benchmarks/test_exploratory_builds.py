"""Frozen PX build lineages stay regenerable, pinned and nonqualifying."""
import copy
import hashlib
import io
import json
import re
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from assembler_bench import adapter_branch_refs, exploratory_policy
from exploratory_builds import audit_pinned_recipes, cli, plan


CLINICAL_MASTER = "8458f9e5d34c39a6694b1fb6a40e055d7ce89553"
# Every explorer uses a frozen comparison lineage. Nine are the exact adapter
# pinned by the live pilot registry or a documented repair descendant of it;
# SAVAGE is the exact adapter pinned by the frozen-ten attestation. ``parent``
# is the adapter commit's immediate parent in the lineage record.
_BENCH_ARGS = {
    "BENCHMARK_ASSEMBLER_SHA256": "benchmark_assembler.py",
    "BENCHMARK_TEST_SHA256": "test_benchmark_assembler.py",
    "CONTAINERFILE_SHA256": "Containerfile.assembler-bench",
    "DEPENDENCY_DONORS_SHA256": "DEPENDENCY-DONORS.md",
}
_REPO = Path(__file__).resolve().parent.parent
DONOR_RECIPE = (_REPO / "docs" / "bench" / "px-unicycler-donor-20261212"
                / "Containerfile.donor-spades-896694ce")
TADPOLE_DONOR_RECIPE = (_REPO / "docs" / "bench" / "px-tadpole-donor-20261212"
                        / "Containerfile.donor-bbtools")
TADPOLE_ADMISSION_REQUEST = (_REPO / "docs" / "bench"
                             / "px-tadpole-donor-20261212"
                             / "oci-admission-request.json")
MINIA_ADMISSION_REQUEST = (_REPO / "docs" / "bench" / "px-experimental-recipes"
                           / "minia-frozen-8458f9e5"
                           / "oci-admission-request.json")
IDBA_ADMISSION_REQUEST = (_REPO / "docs" / "bench" / "px-experimental-recipes"
                          / "idba-ud-kmax512"
                          / "oci-admission-request.json")
RAY_ADMISSION_REQUEST = (_REPO / "docs" / "bench" / "px-experimental-recipes"
                         / "ray-frozen-8458f9e5"
                         / "oci-admission-request.json")
RAY_RECIPE = (_REPO / "docs" / "bench" / "px-experimental-recipes"
              / "ray-rayplatform-c8d9fe2.json")
SKESA_ADMISSION_REQUEST = (_REPO / "docs" / "bench" / "px-experimental-recipes"
                           / "skesa-frozen-8458f9e5"
                           / "oci-admission-request.json")
TADPOLE_DONOR_ATTESTATION = (_REPO / "docs" / "bench"
                             / "px-tadpole-donor-20261212"
                             / "donor-attestation.json")
UNICYCLER_CANARY_PLAN = (_REPO / "benchmarks" / "exploratory_builds"
                        / "frozen_unicycler_canary_plan.json")
TADPOLE_CANARY_PLAN = (_REPO / "benchmarks" / "exploratory_builds"
                       / "frozen_tadpole_canary_plan.json")
UNICYCLER_CANARY_ADMISSION_REQUEST = (
    _REPO / "docs" / "bench" / "px-unicycler-canary-20261214"
    / "oci-canary-admission-request.json")
FROZEN_TEN_ATTESTATION = (_REPO / "benchmarks" / "assembler_bench"
                         / "px_frozen_ten_attestation.json")
DONOR_ARG = re.compile(r"^ARG ([A-Z0-9_]+)=(.*)$", re.MULTILINE)
EXPECTED = {
    "skesa": {
        "branch": "bench/assembler-skesa-vector-retry-20261213",
        "commit": "bb724833fea0fd31706c3a9a9a34abc0549b7db6",
        "parent": "2fb3cd5af8769f834635b21187738cf90565c349",
        "hash_args": {
            "MICALL_ADAPTER_SHA256": "benchmark_assembler.py",
            "MICALL_DENOVO_SHA256": "denovo.py",
            "CONTAINERFILE_SHA256": "Containerfile.assembler-bench",
            "DEPENDENCY_DONORS_SHA256": "DEPENDENCY-DONORS.md",
        },
    },
    "idba-ud": {
        "branch": "bench/assembler-idba-ud-frozen-8458f9e5",
        "commit": "ea51b5030edf6a6c89c36ffa3d48fac15b2cb1c9",
        "parent": CLINICAL_MASTER,
        "hash_args": {
            "MICALL_ADAPTER_SHA256": "benchmark_assembler.py",
            "MICALL_DENOVO_SHA256": "denovo.py",
            "CONTAINERFILE_SHA256": "Containerfile.assembler-bench",
            "DEPENDENCY_DONORS_SHA256": "DEPENDENCY-DONORS.md",
        },
    },
    "minia": {
        "branch": "bench/assembler-minia-content-multiset-zKKK-20261221",
        "commit": "3e151b0c663e51142c0eb5042bfe9173d9af6b20",
        "parent": "ff75f0f2dca4b8b26dd8520638e4981d02484fbe",
        "hash_args": {
            "MICALL_ADAPTER_SHA256": "benchmark_assembler.py",
            "MICALL_DENOVO_SHA256": "denovo.py",
            "CONTAINERFILE_SHA256": "Containerfile.assembler-bench",
            "DEPENDENCY_DONORS_SHA256": "DEPENDENCY-DONORS.md",
        },
    },
    "unicycler": {
        "branch": "bench/minimal-8458f9e5-unicycler-20261123",
        "commit": "5ad7874fe193043fa378063efc123018bff546da",
        "parent": CLINICAL_MASTER,
        "hash_args": _BENCH_ARGS,
    },
    "tadpole": {
        "branch": "bench/minimal-8458f9e5-tadpole-headers-20261124",
        "commit": "3fd7f695c378875fd7b3b80ca263601a66476c2f",
        "parent": "3bada6131be34aa4305940ebced6e7f97e68868f",
        "hash_args": _BENCH_ARGS,
    },
    "soapdenovo2": {
        "branch": "bench/minimal-8458f9e5-soapdenovo2-readlen-20261124",
        "commit": "39cfa22fad92157680382d1ea124b70b2e8515b3",
        "parent": "02aff63992d68ba4a9c98e6917ad27bb402a58f1",
        "hash_args": _BENCH_ARGS,
    },
    "fermi-lite": {
        "branch": "bench/frozen-8458f9e5-fermi-lite-20261123",
        "commit": "7947c2a201cf942ca11e76faf0f3a23a900c0d5c",
        "parent": CLINICAL_MASTER,
        "hash_args": _BENCH_ARGS,
    },
    "ray": {
        "branch": "bench/assembler-ray-frozen-8458f9e5",
        "commit": "9e02a9205fc338e1be4f0cd4a8dd4a13b406ae88",
        "parent": CLINICAL_MASTER,
        "hash_args": {
            "MICALL_ADAPTER_SHA256": "benchmark_assembler.py",
            "MICALL_DENOVO_SHA256": "denovo.py",
            "CONTAINERFILE_SHA256": "Containerfile.assembler-bench",
        },
    },
    "penguin": {
        "branch": "bench/frozen-8458f9e5-penguin-20261123",
        "commit": "8e7c55a3ebcaa4584cb09b1ac743bb5320bd1257",
        "parent": CLINICAL_MASTER,
        # The frozen penguin Containerfile takes no adapter hash build args.
        "hash_args": {},
    },
    "savage-denovo": {
        "branch": "bench/frozen-8458f9e5-savage-20261123",
        "commit": "0919ffa97f609b6f0b650ce834f0fc79822f18e5",
        "parent": CLINICAL_MASTER,
        # The frozen SAVAGE Containerfile takes no adapter hash build args.
        "hash_args": {},
    },
}


class TestFrozenBuildLineages(unittest.TestCase):
    def setUp(self):
        self.document = json.loads(plan.PLANS.read_text())
        self.rows = {row["id"]: row for row in self.document["builds"]}

    def check_mutant(self, change):
        mutated = copy.deepcopy(self.document)
        change(mutated)
        with tempfile.TemporaryDirectory() as directory:
            target = Path(directory) / "build_plans.json"
            target.write_text(plan.dumps(mutated))
            with self.assertRaises(ValueError):
                plan.validate_document(target, plan.REGISTRY)

    def test_committed_plan_is_byte_identical_to_regeneration(self):
        self.assertEqual(plan.dumps(plan.generate()), plan.PLANS.read_text())

    def test_committed_registry_is_ci_portable(self):
        # The checked-in registry is the source-only template for GitHub CI;
        # promoted image/pilot rows and their host-private receipts belong to
        # the private runtime registry. This template must therefore validate
        # where the host provenance root does not exist.
        with tempfile.TemporaryDirectory() as directory:
            checked = exploratory_policy.checked(
                plan.REGISTRY, provenance_root=directory)
        self.assertEqual(
            {row["status"] for row in checked["candidates"]},
            {"source-pinned"})

    def test_plan_tags_are_unique_and_never_reuse_a_measured_pilot(self):
        # The Unicycler pilot occupies the bare adapter-prefix tag, so the
        # upstream-donor rebuild must not move that tag to a different image.
        tags = [row["image_tag"] for row in self.document["builds"]]
        self.assertEqual(len(tags), len(set(tags)))
        self.assertEqual(set(plan.TAG_SUFFIXES), {"unicycler"})
        lineage = json.loads(plan.FROZEN_LINEAGE["unicycler"].read_text())
        self.assertEqual(plan.TAG_SUFFIXES["unicycler"],
                         "-spades" + lineage["spades_source_commit"][:8])
        self.assertEqual(
            self.rows["unicycler"]["image_tag"],
            "localhost/ivanka-exploratory-unicycler:"
            "5ad7874fe193-spades896694ce")
        for tool in EXPECTED:
            if tool != "unicycler":
                self.assertEqual(
                    self.rows[tool]["image_tag"],
                    "localhost/ivanka-exploratory-%s:%s"
                    % (tool, self.rows[tool]["adapter_commit"][:12]))

    def test_frozen_tool_set_matches_verified_lineages(self):
        self.assertEqual(plan.FROZEN_TOOLS, set(EXPECTED))
        self.assertEqual(set(plan.RECIPES), set(EXPECTED))
        self.assertEqual(set(plan.BASELINES), set(EXPECTED))
        self.assertEqual(set(plan.FROZEN_LINEAGE), set(EXPECTED))

    def test_frozen_tools_bind_donor_containerfile_on_clinical_master(self):
        for tool, expected in EXPECTED.items():
            with self.subTest(tool=tool):
                row = self.rows[tool]
                joined = " ".join(row["command_template"])
                self.assertEqual(row["adapter_branch"], expected["branch"])
                self.assertEqual(row["adapter_branch"],
                                 plan.ADAPTER_BRANCHES[tool])
                self.assertEqual(row["adapter_commit"], expected["commit"])
                self.assertEqual(row["common_baseline_commit"],
                                 CLINICAL_MASTER)
                self.assertEqual(row["recipe"], "Containerfile.assembler-bench")
                self.assertIn("MICALL_BASE_COMMIT=" + CLINICAL_MASTER, joined)
                self.assertIn("MICALL_SOURCE_COMMIT=" + expected["commit"],
                              joined)
                self.assertIn("ASSEMBLER_TOOL_IMAGE={ASSEMBLER_TOOL_IMAGE}",
                              joined)
                self.assertNotIn("MICALL_FORK_SOURCE_COMMIT", joined)
                self.assertFalse(row["build_ready"])
                self.assertTrue(row["blockers"])

    def test_frozen_lineage_records_match_staged_fixtures(self):
        for tool, expected in EXPECTED.items():
            with self.subTest(tool=tool):
                lineage = json.loads(plan.FROZEN_LINEAGE[tool].read_text())
                self.assertEqual(lineage["clinical_master"], CLINICAL_MASTER)
                self.assertEqual(lineage["adapter_branch"], expected["branch"])
                self.assertEqual(lineage["adapter_commit"], expected["commit"])
                self.assertEqual(lineage["adapter_parent"], expected["parent"])
                self.assertNotEqual(lineage["superseded_lineage"]["commit"],
                                    lineage["adapter_commit"])
                self.assertEqual(lineage["adapter_repo"],
                                 "https://github.com/ottojung/MiCall.git")
                self.assertEqual(lineage["recipe"],
                                 "Containerfile.assembler-bench")
                self.assertEqual(
                    adapter_branch_refs.branch_for(tool, expected["commit"]),
                    expected["branch"])
                fixtures = (plan.FROZEN_LINEAGE[tool].parent
                            / "fixtures" / ("frozen-" + tool))
                for name, digest in lineage["staged_file_sha256"].items():
                    with self.subTest(file=name):
                        blob = (fixtures / name).read_bytes()
                        self.assertEqual(hashlib.sha256(blob).hexdigest(),
                                         digest)
                staged = lineage["staged_file_sha256"]
                args = self.rows[tool]["recipe_args"]
                for arg, staged_name in expected["hash_args"].items():
                    with self.subTest(arg=arg):
                        self.assertEqual(args[arg], staged[staged_name])
                if tool == "unicycler":
                    # The attested donor/adapter build is the only frozen
                    # tool whose lineage names concrete image identities.
                    attested = lineage["attested_build"]
                    self.assertRegex(lineage["donor_image_id"],
                                     r"\A[0-9a-f]{64}\Z")
                    self.assertRegex(lineage["final_image_sha256"],
                                     r"\A[0-9a-f]{64}\Z")
                    self.assertNotEqual(lineage["donor_image_id"],
                                        attested["final_image_id"])
                    self.assertEqual(attested["adapter_commit"],
                                     expected["commit"])
                    self.assertEqual(attested["donor_spades_core_sha256"],
                                     lineage["spades_core_sha256"])
                elif tool == "tadpole":
                    # Attested by the granted 2026-12-21 exclusive window:
                    # opaque identities, never the historical pilot image.
                    self.assertRegex(lineage["donor_image_id"],
                                     r"\A[0-9a-f]{64}\Z")
                    self.assertRegex(lineage["final_image_sha256"],
                                     r"\A[0-9a-f]{64}\Z")
                    self.assertNotEqual(lineage["donor_image_id"],
                                        lineage["existing_image_evidence"]["image_sha256"])
                    self.assertNotEqual(lineage["final_image_sha256"],
                                        lineage["existing_image_evidence"]["image_sha256"])
                else:
                    self.assertIsNone(lineage["donor_image_id"])
                    self.assertIsNone(lineage["final_image_sha256"])
                self.assertEqual(lineage["tool_source_repo"],
                                 self.rows[tool]["tool_source_repo"])
                self.assertEqual(lineage["tool_source_commit"],
                                 self.rows[tool]["tool_source_commit"])

    def test_unicycler_donor_recipe_binds_the_frozen_lineage(self):
        # The donor recipe is the reviewed description of the one missing
        # Unicycler image. Bind its pins to the lineage and frozen-parent
        # records so an edit cannot silently build a different tool pair.
        lineage = json.loads(plan.FROZEN_LINEAGE["unicycler"].read_text())
        attestation = json.loads(FROZEN_TEN_ATTESTATION.read_text())
        text = DONOR_RECIPE.read_text()
        args = dict(DONOR_ARG.findall(text))
        self.assertEqual(args["MICALL_PARENT_IMAGE"],
                         attestation["frozen_parent_image_sha256"])
        self.assertEqual(args["SPADES_ARCHIVE_SHA256"],
                         lineage["spades_archive_sha256"])
        self.assertEqual(args["SPADES_SOURCE_COMMIT"],
                         lineage["spades_source_commit"])
        self.assertEqual(args["UNICYCLER_SOURCE_COMMIT"],
                         lineage["tool_source_commit"])
        self.assertEqual(args["UNICYCLER_ARCHIVE_SHA256"],
                         lineage["tool_archive_sha256"])
        self.assertEqual(args["UNICYCLER_CPP_SHA256"],
                         lineage["cpp_functions_sha256"])
        # Both sources are content addressed; a live clone would make the
        # donor depend on network state rather than the pinned inputs.
        self.assertNotIn("git clone", text)
        self.assertIn("COPY spades-v3.15.5.tar.gz", text)
        self.assertIn("COPY unicycler-1429301e.tar.gz", text)
        self.assertIn("unicycler-%s.tar.gz"
                      % lineage["tool_source_commit"][:8], text)
        # The core hash is an output of the pinned-source build: the recipe
        # keeps an empty default and the lineage records only the attested
        # value from the executed donor.
        self.assertEqual(args["SPADES_CORE_SHA256"], "")
        self.assertRegex(lineage["spades_core_sha256"], r"\A[0-9a-f]{64}\Z")
        # The adapter image syncs the MiCall venv, which removes packages
        # outside its lockfile. Keep both native tools on the system Python
        # (which still ships distutils) rather than in that venv.
        text = DONOR_RECIPE.read_text()
        self.assertNotIn("/opt/venv", text)
        self.assertIn("/usr/bin/python3 setup.py install", text)
        self.assertIn("exec /usr/bin/python3 /opt/spades/bin/spades.py", text)

    def test_tadpole_donor_recipe_binds_the_frozen_lineage(self):
        # The donor recipe is the reviewed description of the missing
        # Tadpole image. Bind its pins to the lineage and frozen-parent
        # records so an edit cannot silently package a different tool.
        lineage = json.loads(plan.FROZEN_LINEAGE["tadpole"].read_text())
        attestation = json.loads(FROZEN_TEN_ATTESTATION.read_text())
        text = TADPOLE_DONOR_RECIPE.read_text()
        args = dict(DONOR_ARG.findall(text))
        self.assertEqual(args["MICALL_PARENT_IMAGE"],
                         attestation["frozen_parent_image_sha256"])
        self.assertEqual(args["BBTOOLS_SOURCE_COMMIT"],
                         lineage["tool_source_commit"])
        self.assertEqual(args["BBTOOLS_ARCHIVE_SHA256"],
                         lineage["tool_archive_sha256"])
        self.assertEqual(args["TADPOLE_SCRIPT_SHA256"],
                         lineage["tool_script_sha256"])
        self.assertRegex(args["BBTOOLS_CLASS_MANIFEST_SHA256"],
                         r"\A[a-f0-9]{64}\Z")
        # The committed archive classes are the measured distribution, and
        # both runtime data trees must survive extraction.
        self.assertIn("find current -name '*.class' | sort", text)
        self.assertIn("test -d /opt/BBTools/resources", text)
        self.assertIn("test -d /opt/BBTools/networks", text)
        # The granted window attested both identities; the historical pilot
        # image stays a different, immutable record.
        self.assertRegex(lineage["donor_image_id"], r"\A[a-f0-9]{64}\Z")
        self.assertRegex(lineage["final_image_sha256"], r"\A[a-f0-9]{64}\Z")
        self.assertNotEqual(lineage["donor_image_id"],
                            lineage["existing_image_evidence"]["image_sha256"])
        # A preparation artifact must not quietly become a build plan.
        self.assertNotIn("px-tadpole-donor", plan.PLANS.read_text())

    def test_tadpole_admission_request_binds_the_plan_and_donor(self):
        # The request is plan-only, but its exact argv and donor identity must
        # not drift from the committed plan or silently name the old pilot.
        request = json.loads(TADPOLE_ADMISSION_REQUEST.read_text())
        row = self.rows["tadpole"]
        lineage = json.loads(plan.FROZEN_LINEAGE["tadpole"].read_text())
        self.assertEqual(request["requested_tool"], "tadpole")
        self.assertFalse(request["attempted"])
        self.assertEqual(request["host"], "marceline-dev")
        self.assertTrue(request["nonqualifying"])
        self.assertFalse(request["grants_promotion"])
        donor = request["digest_inputs"]
        self.assertRegex(donor["donor_image_digest"],
                         r"\Asha256:[a-f0-9]{64}\Z")
        self.assertRegex(donor["donor_image_id"], r"\A[a-f0-9]{64}\Z")
        self.assertEqual(donor["target_tag"], row["image_tag"])
        # The measured pilot is the Debian-SPAdes image; a request that named
        # it as donor would rebuild the wrong tool pair.
        self.assertNotEqual(donor["donor_image_id"],
                            lineage["existing_image_evidence"]["image_sha256"])
        # The packet named the donor that was later lost; the lineage now
        # carries the different identity attested by the granted window.
        self.assertRegex(lineage["donor_image_id"], r"\A[a-f0-9]{64}\Z")
        self.assertRegex(lineage["final_image_sha256"], r"\A[a-f0-9]{64}\Z")
        self.assertNotEqual(lineage["donor_image_id"], donor["donor_image_id"])
        tokens = request["relocatable_tokens"]
        command = plan.render(
            self.document, "tadpole", None, None,
            tokens["adapter_checkout"], tokens["registry"],
            {"ASSEMBLER_TOOL_IMAGE": donor["donor_image_digest"],
             "TOOL_IMAGE_ID": donor["donor_image_id"]})
        self.assertEqual(request["render"]["resolved_command"], command)
        self.assertNotIn("TOOL_BINARY_SHA256", " ".join(command))
        canary = request["minimal_physical_canary"]
        self.assertTrue(canary["plan_only"])
        self.assertFalse(canary["executed"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["gated_on_parent_global_admission_receipt"])
        policy = json.loads(plan.REGISTRY.read_text())["policy"]
        self.assertEqual(canary["resource_bounds"]["rss_bytes_max"],
                         policy["max_sampled_process_tree_rss_bytes"])
        self.assertEqual(canary["resource_bounds"]["wall_seconds_max"],
                         policy["max_container_wall_seconds"])
        # The same no-reference rule that guards the plan guards this packet.
        self.assertIsNone(plan.FORBIDDEN.search(
            TADPOLE_ADMISSION_REQUEST.read_text()))

    def test_minia_admission_request_binds_the_plan_and_donor(self):
        # The request is plan-only, but its exact argv and donor identity must
        # not drift from the committed plan.
        request = json.loads(MINIA_ADMISSION_REQUEST.read_text())
        row = self.rows["minia"]
        lineage = json.loads(plan.FROZEN_LINEAGE["minia"].read_text())
        self.assertEqual(request["requested_tool"], "minia")
        self.assertFalse(request["attempted"])
        self.assertEqual(request["host"], "marceline-dev")
        self.assertTrue(request["nonqualifying"])
        self.assertFalse(request["grants_promotion"])
        donor = request["digest_inputs"]
        self.assertRegex(donor["donor_image_digest"],
                         r"\Asha256:[a-f0-9]{64}\Z")
        self.assertRegex(donor["donor_image_id"], r"\A[a-f0-9]{64}\Z")
        self.assertEqual(donor["target_tag"], row["image_tag"])
        # The only local donor is the existing frozen image. Naming it in a
        # packet must not turn it into an attested final lineage.
        self.assertEqual(donor["donor_image_id"],
                         lineage["existing_image_evidence"]["image_sha256"])
        self.assertFalse(donor["existing_pilot_image_is_committed_recipe"])
        self.assertIsNone(lineage["donor_image_id"])
        self.assertIsNone(lineage["final_image_sha256"])
        tokens = request["relocatable_tokens"]
        command = plan.render(
            self.document, "minia", None, donor["native_binary_sha256"],
            tokens["adapter_checkout"], tokens["registry"],
            {"ASSEMBLER_TOOL_IMAGE": donor["donor_image_digest"],
             "TOOL_IMAGE_ID": donor["donor_image_id"]})
        self.assertEqual(request["render"]["resolved_command"], command)
        self.assertIn("TOOL_BINARY_SHA256=" + donor["native_binary_sha256"],
                      command)
        canary = request["minimal_physical_canary"]
        self.assertTrue(canary["plan_only"])
        self.assertFalse(canary["executed"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["gated_on_parent_global_admission_receipt"])
        policy = json.loads(plan.REGISTRY.read_text())["policy"]
        self.assertEqual(canary["resource_bounds"]["rss_bytes_max"],
                         policy["max_sampled_process_tree_rss_bytes"])
        self.assertEqual(canary["resource_bounds"]["wall_seconds_max"],
                         policy["max_container_wall_seconds"])
        # No registry entry may be proposed without a committed-recipe image.
        self.assertFalse(request["registry_advancement"]["allowed"])
        # The same no-reference rule that guards the plan guards this packet.
        self.assertIsNone(plan.FORBIDDEN.search(
            MINIA_ADMISSION_REQUEST.read_text()))

    def test_idba_admission_request_binds_the_plan_and_donor(self):
        # This packet predates the other PX-A requests, so its bindings are
        # checked here rather than trusted from a one-off review.
        request = json.loads(IDBA_ADMISSION_REQUEST.read_text())
        row = self.rows["idba-ud"]
        lineage = json.loads(plan.FROZEN_LINEAGE["idba-ud"].read_text())
        self.assertEqual(request["requested_tool"], "idba-ud")
        self.assertFalse(request["attempted"])
        self.assertEqual(request["host"], "marceline-dev")
        donor = request["digest_inputs"]
        self.assertRegex(donor["donor_image_digest"],
                         r"\Asha256:[a-f0-9]{64}\Z")
        self.assertEqual(donor["target_tag"], row["image_tag"])
        self.assertEqual(donor["adapter_commit"], row["adapter_commit"])
        self.assertEqual(donor["source_commit"], row["tool_source_commit"])
        self.assertEqual(donor["native_binary_sha256"],
                         row["attested_binary_sha256"])
        self.assertEqual(donor["native_binary_sha256"],
                         lineage["native_binary_sha256"])
        self.assertEqual(donor["native_helper_sha256"],
                         lineage["native_helper_sha256"])
        # The request repackages the pinned adapter over the preserved donor
        # image: that donor is the parent of the later measured overlay, not
        # the overlay itself, so the two identities must not be conflated.
        donor_id = donor["donor_image_digest"].split(":", 1)[1]
        self.assertEqual(donor_id,
                         lineage["later_overlay"]["parent_image_sha256"])
        self.assertNotEqual(
            donor_id, lineage["existing_image_evidence"]["image_sha256"])
        # A donor named in a packet is not an attested final lineage.
        self.assertIsNone(lineage["donor_image_id"])
        self.assertIsNone(lineage["final_image_sha256"])
        # The historical patch attestation is explicitly not reproducible.
        self.assertFalse(donor["historical_attested_patch_reproducible"])
        tokens = request["relocatable_tokens"]
        command = plan.render(
            self.document, "idba-ud", None, donor["native_binary_sha256"],
            tokens["adapter checkout / build context"],
            tokens["--registry value"],
            {"ASSEMBLER_TOOL_IMAGE": donor["donor_image_digest"],
             "TOOL_IMAGE_ID": donor_id})
        self.assertEqual(request["resolved_command_example"], command)
        receipt = request["expected_receipt"]
        self.assertEqual(receipt["schema"],
                         "ivanka.exploratory.image.receipt.v1")
        required = receipt["required_fields"]
        self.assertEqual(required["tool_id"], "idba-ud")
        self.assertEqual(required["source_commit"], row["tool_source_commit"])
        self.assertEqual(required["adapter_commit"], row["adapter_commit"])
        self.assertEqual(required["native_binary_sha256"],
                         row["attested_binary_sha256"])
        self.assertIs(required["pilot"], False)
        self.assertIs(required["benchmark"], False)
        canary = request["minimal_physical_canary"]
        self.assertTrue(canary["plan_only"])
        self.assertFalse(canary["executed"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["gated_on_parent_global_admission_receipt"])
        self.assertTrue(canary["no_reference_or_truth_input"])
        self.assertTrue(canary["no_score"])
        self.assertTrue(canary["not_a_benchmark"])
        policy = json.loads(plan.REGISTRY.read_text())["policy"]
        self.assertEqual(canary["resource_bounds"]["rss_bytes_max"],
                         policy["max_sampled_process_tree_rss_bytes"])
        self.assertEqual(canary["resource_bounds"]["wall_seconds_max"],
                         policy["max_container_wall_seconds"])
        # The same no-reference rule that guards the plan guards this packet.
        self.assertIsNone(plan.FORBIDDEN.search(
            IDBA_ADMISSION_REQUEST.read_text()))

    def test_idba_kmax_patch_serializations_are_reconciled(self):
        # Three hashes name the same one-line change in different records:
        # this packet's git-format patch, the overlay receipt's kmax512 entry
        # and the frozen kMax512 receipt's source_patch_sha256. The first two
        # are reproducible; the receipt value is historical provenance only.
        patch = (IDBA_ADMISSION_REQUEST.parent
                 / "idba-kmax512.patch").read_text()
        hunk = patch[patch.index("@@"):]
        # git diff appends the enclosing function name to the hunk header;
        # GNU diff -u, which produced the overlay serialization, does not.
        hunk = re.sub(r"^(@@ -\d+,\d+ \+\d+,\d+ @@).*$", r"\1", hunk,
                      count=1, flags=re.MULTILINE)
        labelled = ("--- a/src/sequence/short_sequence.h\n"
                    "+++ b/src/sequence/short_sequence.h\n" + hunk)
        self.assertEqual(
            hashlib.sha256(labelled.encode()).hexdigest(),
            "52673198e44b75bbe3c201d119b64ea9e8669f66e5410ae63d122c56f8afabd1")

    def test_ray_admission_request_requires_a_zlib_capable_donor(self):
        # The historical Ray ELF has no libz/gz* symbols: a donor image that
        # carries it cannot consume the cohort's gzipped FASTQ. Naming it as
        # the expected in-image binary would admit a known-broken build.
        request = json.loads(RAY_ADMISSION_REQUEST.read_text())
        lineage = json.loads(plan.FROZEN_LINEAGE["ray"].read_text())
        historical = lineage["existing_image_evidence"]["native_binary_sha256"]
        self.assertEqual(
            historical,
            "3e93abc529fc9120cfbf97459049b8d0ac6794bc60918862cf61a85d1b5fbd86")
        required = request["expected_receipt"]["required_fields"]
        self.assertNotEqual(required["native_binary_sha256"], historical)
        self.assertIn("never predeclared", required["native_binary_sha256"])
        donor = request["donor_reconstruction"]
        self.assertEqual(donor["historical_no_zlib_elf_sha256"], historical)
        self.assertFalse(donor["historical_elf_admissible"])

    def test_ray_admission_request_binds_the_plan_and_donor(self):
        # The request is plan-only, but its rendered argv template, source
        # pins and adapter hashes must not drift from the committed plan.
        request = json.loads(RAY_ADMISSION_REQUEST.read_text())
        row = self.rows["ray"]
        lineage = json.loads(plan.FROZEN_LINEAGE["ray"].read_text())
        recipe = json.loads(RAY_RECIPE.read_text())
        self.assertEqual(request["requested_tool"], "ray")
        self.assertFalse(request["attempted"])
        self.assertEqual(request["host"], "marceline-dev")
        self.assertTrue(request["nonqualifying"])
        self.assertFalse(request["grants_promotion"])
        source = request["source_build"]
        self.assertEqual(source["tool_source_commit"],
                         lineage["tool_source_commit"])
        self.assertEqual(source["sibling_source_commit"],
                         lineage["sibling_source_commit"])
        self.assertEqual(source["make_variables"],
                         recipe["build_verification"]["make_variables"])
        self.assertEqual(source["make_variables"], {"HAVE_LIBZ": "y"})
        self.assertTrue(recipe["build_verification"]["require_zlib"])
        self.assertIsNone(source["elf_sha256"])
        self.assertTrue(any("nonzero" in item
                            for item in source["gzip_read_probe"]["require"]))
        donor = request["donor_reconstruction"]
        self.assertEqual(donor["base_image"], recipe["frozen_parent"])
        self.assertEqual(
            donor["base_manifest_digest"],
            "sha256:52e6bed1b52e2cb4c21cdde850b86e82caa96f05b82271978e9cae34305d5eff")
        self.assertIsNone(donor["donor_image_id"])
        self.assertIsNone(donor["donor_manifest_digest"])
        self.assertIsNone(lineage["donor_image_id"])
        self.assertIsNone(lineage["final_image_sha256"])
        build = request["adapter_build"]
        self.assertEqual(build["adapter_commit"], row["adapter_commit"])
        self.assertEqual(build["target_tag"], row["image_tag"])
        self.assertEqual(build["staged_file_sha256"],
                         lineage["staged_file_sha256"])
        self.assertIsNone(build["tool_image_id"])
        self.assertIsNone(build["tool_binary_sha256"])
        self.assertIsNone(build["final_image_sha256"])
        required = request["expected_receipt"]["required_fields"]
        self.assertEqual(required["adapter_commit"], row["adapter_commit"])
        self.assertEqual(required["source_commit"], row["tool_source_commit"])
        self.assertIs(required["pilot"], False)
        self.assertIs(required["benchmark"], False)
        placeholders = request["render"]["placeholder_values"]
        command = plan.render(
            self.document, "ray", None, placeholders["TOOL_BINARY_SHA256"],
            placeholders["ADAPTER_CHECKOUT"], placeholders["REGISTRY_PATH"],
            {"ASSEMBLER_TOOL_IMAGE": placeholders["ASSEMBLER_TOOL_IMAGE"],
             "TOOL_IMAGE_ID": placeholders["TOOL_IMAGE_ID"]})
        self.assertEqual(request["render"]["template_command"], command)
        canary = request["minimal_physical_canary"]
        self.assertTrue(canary["plan_only"])
        self.assertFalse(canary["executed"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["gated_on_parent_global_admission_receipt"])
        self.assertTrue(canary["gzip_read_probe"]["required"])
        policy = json.loads(plan.REGISTRY.read_text())["policy"]
        self.assertEqual(canary["resource_bounds"]["rss_bytes_max"],
                         policy["max_sampled_process_tree_rss_bytes"])
        self.assertEqual(canary["resource_bounds"]["wall_seconds_max"],
                         policy["max_container_wall_seconds"])
        # No registry entry may be proposed without a committed-recipe image.
        self.assertFalse(request["registry_advancement"]["allowed"])
        # The same no-reference rule that guards the plan guards this packet.
        self.assertIsNone(plan.FORBIDDEN.search(
            RAY_ADMISSION_REQUEST.read_text()))

    def test_skesa_admission_request_binds_the_plan_and_donor(self):
        # The request is plan-only, but its exact argv and donor identity must
        # not drift from the committed plan.
        request = json.loads(SKESA_ADMISSION_REQUEST.read_text())
        row = self.rows["skesa"]
        lineage = json.loads(plan.FROZEN_LINEAGE["skesa"].read_text())
        self.assertEqual(request["requested_tool"], "skesa")
        self.assertFalse(request["attempted"])
        self.assertEqual(request["host"], "marceline-dev")
        self.assertTrue(request["nonqualifying"])
        self.assertFalse(request["grants_promotion"])
        donor = request["digest_inputs"]
        self.assertRegex(donor["donor_image_digest"],
                         r"\Asha256:[a-f0-9]{64}\Z")
        self.assertRegex(donor["donor_image_id"], r"\A[a-f0-9]{64}\Z")
        self.assertEqual(donor["target_tag"], row["image_tag"])
        # The only local donor is the existing frozen image. Naming it in a
        # packet must not turn it into an attested final lineage.
        self.assertEqual(donor["donor_image_id"],
                         lineage["existing_image_evidence"]["image_sha256"])
        self.assertFalse(donor["existing_pilot_image_is_committed_recipe"])
        self.assertIsNone(lineage["donor_image_id"])
        self.assertIsNone(lineage["final_image_sha256"])
        tokens = request["relocatable_tokens"]
        command = plan.render(
            self.document, "skesa", None, donor["native_binary_sha256"],
            tokens["adapter_checkout"], tokens["registry"],
            {"ASSEMBLER_TOOL_IMAGE": donor["donor_image_digest"],
             "TOOL_IMAGE_ID": donor["donor_image_id"]})
        self.assertEqual(request["render"]["resolved_command"], command)
        self.assertIn("TOOL_BINARY_SHA256=" + donor["native_binary_sha256"],
                      command)
        canary = request["minimal_physical_canary"]
        self.assertTrue(canary["plan_only"])
        self.assertFalse(canary["executed"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["gated_on_parent_global_admission_receipt"])
        cases = {case["name"]: case for case in canary["cases"]}
        self.assertEqual(set(cases), {"zero_contig_case", "vector_retry_case"})
        # A legitimate zero-contig SKESA run is an empty FASTA, and the
        # vector-retry case must record the bounded retry it exercises.
        self.assertEqual(
            cases["zero_contig_case"]["expected_in_image"]["adapter_output_sha256"],
            hashlib.sha256(b"").hexdigest())
        self.assertEqual(
            cases["vector_retry_case"]["measured_host_side"]["adapter_contigs"], 1)
        self.assertTrue(
            cases["vector_retry_case"]["measured_host_side"]["retry_lines"])
        policy = json.loads(plan.REGISTRY.read_text())["policy"]
        self.assertEqual(canary["resource_bounds"]["rss_bytes_max"],
                         policy["max_sampled_process_tree_rss_bytes"])
        self.assertEqual(canary["resource_bounds"]["wall_seconds_max"],
                         policy["max_container_wall_seconds"])
        # No registry entry may be proposed without a committed-recipe image.
        self.assertFalse(request["registry_advancement"]["allowed"])
        # The same no-reference rule that guards the plan guards this packet.
        self.assertIsNone(plan.FORBIDDEN.search(
            SKESA_ADMISSION_REQUEST.read_text()))

    def test_tadpole_donor_attestation_binds_the_verified_image(self):
        # The donor was built and smoke-tested before the final adapter
        # image. Bind its recorded identity to the pinned inputs so an edit
        # cannot claim a different tool distribution; its own final-image
        # field stays null because that record never attested one.
        lineage = json.loads(plan.FROZEN_LINEAGE["tadpole"].read_text())
        parent = json.loads(FROZEN_TEN_ATTESTATION.read_text())
        recipe = dict(DONOR_ARG.findall(TADPOLE_DONOR_RECIPE.read_text()))
        record = json.loads(TADPOLE_DONOR_ATTESTATION.read_text())
        self.assertEqual(record["schema"],
                         "ivanka.exploratory.tadpole-donor-attestation.v1")
        self.assertEqual(record["tool_source_repo"],
                         lineage["tool_source_repo"])
        self.assertEqual(record["tool_source_commit"],
                         lineage["tool_source_commit"])
        self.assertEqual(record["tool_archive_sha256"],
                         lineage["tool_archive_sha256"])
        self.assertEqual(record["tool_script_sha256"],
                         lineage["tool_script_sha256"])
        self.assertEqual(record["class_manifest_sha256"],
                         recipe["BBTOOLS_CLASS_MANIFEST_SHA256"])
        self.assertEqual(record["frozen_parent_image_id"],
                         parent["frozen_parent_image_sha256"])
        self.assertRegex(record["donor_image_id"], r"\A[0-9a-f]{64}\Z")
        self.assertRegex(record["donor_image_sha256"],
                         r"\Asha256:[0-9a-f]{64}\Z")
        self.assertNotEqual(record["donor_image_id"],
                            record["donor_image_sha256"].removeprefix("sha256:"))
        smoke = record["native_smoke"]
        self.assertEqual(smoke["exit_status"], 0)
        self.assertEqual(smoke["contigs"], 1)
        self.assertEqual(smoke["longest_contig_bp"], 585)
        self.assertRegex(smoke["output_sha256"], r"\A[0-9a-f]{64}\Z")
        self.assertIsNone(record["final_adapter_image"]["final_image_sha256"])
        # The historical donor attestation is not the lineage claim. The
        # granted window attested both identities separately, and this older
        # donor record is a different identity from the attested donor.
        self.assertRegex(lineage["donor_image_id"], r"\A[0-9a-f]{64}\Z")
        self.assertRegex(lineage["final_image_sha256"], r"\A[0-9a-f]{64}\Z")
        self.assertNotEqual(lineage["donor_image_id"], record["donor_image_id"])

    def test_frozen_lineage_records_preserve_existing_image_evidence(self):
        for tool in EXPECTED:
            with self.subTest(tool=tool):
                lineage = json.loads(plan.FROZEN_LINEAGE[tool].read_text())
                evidence = lineage["existing_image_evidence"]
                self.assertFalse(evidence["exact_committed_recipe_match"])
                self.assertTrue(evidence["reason"].strip())
                if evidence.get("image_evidence_absent"):
                    # SAVAGE has only a source-only donor receipt: no OCI
                    # image and no image registry entry exist, so those
                    # digests are explicitly null rather than invented.
                    self.assertIsNone(evidence["image_sha256"])
                    self.assertIsNone(evidence["registry_sha256"])
                    self.assertRegex(evidence["receipt_sha256"],
                                     r"\A[a-f0-9]{64}\Z")
                else:
                    for field in ("image_sha256", "receipt_sha256",
                                  "registry_sha256"):
                        with self.subTest(field=field):
                            self.assertRegex(evidence[field],
                                             r"\A[a-f0-9]{64}\Z")
                if tool in ("unicycler", "tadpole"):
                    # The attested build names a donor and a final image;
                    # the historical pilot evidence above stays untouched.
                    self.assertRegex(lineage["donor_image_id"],
                                     r"\A[0-9a-f]{64}\Z")
                    self.assertRegex(lineage["final_image_sha256"],
                                     r"\A[0-9a-f]{64}\Z")
                else:
                    self.assertIsNone(lineage["donor_image_id"])
                    self.assertIsNone(lineage["final_image_sha256"])

    def test_unicycler_canary_plan_binds_the_attested_image(self):
        # The canary plan is what a future admitted pilot reads for its image
        # and guard bounds. Bind every identity to the lineage so a stale tag
        # or digest cannot silently run the old Debian-SPAdes pilot image.
        canary = json.loads(UNICYCLER_CANARY_PLAN.read_text())
        lineage = json.loads(plan.FROZEN_LINEAGE["unicycler"].read_text())
        attested = lineage["attested_build"]
        self.assertEqual(canary["lineage_commit"], lineage["adapter_commit"])
        self.assertEqual(canary["donor_evidence_commit"],
                         lineage["donor_evidence_commit"])
        self.assertEqual(canary["image_tag"], attested["final_image_tag"])
        self.assertEqual(canary["final_image_sha256"],
                         lineage["final_image_sha256"])
        self.assertEqual(canary["final_image_id"], attested["final_image_id"])
        self.assertEqual(canary["donor_image_id"],
                         lineage["donor_image_id"])
        self.assertEqual(canary["donor_image_sha256"],
                         attested["donor_image_sha256"])
        self.assertEqual(canary["spades_core_sha256"],
                         lineage["spades_core_sha256"])
        self.assertEqual(canary["cpp_functions_sha256"],
                         lineage["cpp_functions_sha256"])
        # Founder Intent 018: the canary is not an available-space gate.
        self.assertEqual(canary["reserve_bytes"], 0)
        self.assertNotIn("min_workspace_free_bytes", canary)
        # Identifying the candidate image is not admission or measurement.
        self.assertFalse(canary["pilot_registry_names_this_image"])
        self.assertFalse(canary["qualifying"])

    def test_tadpole_canary_plan_binds_the_attested_image(self):
        # The granted window rebuilt the Tadpole images as new identities. The
        # plan-only canary packet records exactly which image an admitted run
        # would bind, so a stale tag or the measured pilot image cannot be
        # substituted silently. It is not admission and selects no case yet.
        canary = json.loads(TADPOLE_CANARY_PLAN.read_text())
        lineage = json.loads(plan.FROZEN_LINEAGE["tadpole"].read_text())
        attested = lineage["attested_build"]
        self.assertEqual(canary["lineage_commit"], lineage["adapter_commit"])
        self.assertEqual(canary["lineage_identity_fields"],
                         ["tool_script_sha256"])
        self.assertEqual(canary["image_tag"], attested["final_image_tag"])
        self.assertEqual(canary["final_image_sha256"],
                         lineage["final_image_sha256"])
        self.assertEqual(canary["final_image_id"],
                         attested["final_image_id"])
        self.assertEqual(canary["donor_image_id"],
                         lineage["donor_image_id"])
        self.assertEqual(canary["donor_image_sha256"],
                         attested["donor_image_sha256"])
        self.assertEqual(canary["tool_script_sha256"],
                         lineage["tool_script_sha256"])
        # The packet is for the rebuilt image, never the measured pilot.
        self.assertNotEqual(canary["final_image_sha256"],
                            lineage["existing_image_evidence"]["image_sha256"])
        self.assertNotEqual(canary["final_image_id"],
                            lineage["existing_image_evidence"]["image_sha256"])
        # Founder Intent 018: the canary is not an available-space gate.
        self.assertEqual(canary["reserve_bytes"], 0)
        self.assertNotIn("min_workspace_free_bytes", canary)
        self.assertFalse(canary["pilot_registry_names_this_image"])
        self.assertFalse(canary["qualifying"])
        self.assertTrue(canary["hidden_evidence_free"])
        self.assertEqual(canary["canaries"],
                         {"physical": 1, "synthetic": 1})

    def test_unicycler_canary_admission_request_binds_the_attested_image(self):
        # The canary request is plan-only. Bind its image identities and exact
        # guarded argv shape to the lineage and canary plan so a later window
        # cannot silently run the historical Debian-SPAdes pilot image.
        request = json.loads(UNICYCLER_CANARY_ADMISSION_REQUEST.read_text())
        lineage = json.loads(plan.FROZEN_LINEAGE["unicycler"].read_text())
        canary = json.loads(UNICYCLER_CANARY_PLAN.read_text())
        attested = lineage["attested_build"]
        self.assertEqual(request["schema"],
                         "ivanka.px.canary-admission-request.v1")
        self.assertEqual(request["requested_tool"], "unicycler")
        self.assertEqual(request["host"], "marceline-dev")
        self.assertTrue(request["nonqualifying"])
        self.assertFalse(request["qualifying"])
        self.assertFalse(request["grants_promotion"])
        inputs = request["digest_inputs"]
        self.assertEqual(
            inputs["canary_plan_sha256"],
            hashlib.sha256(UNICYCLER_CANARY_PLAN.read_bytes()).hexdigest())
        self.assertEqual(
            inputs["lineage_sha256"],
            hashlib.sha256(plan.FROZEN_LINEAGE["unicycler"].read_bytes())
            .hexdigest())
        self.assertEqual(inputs["adapter_commit"], lineage["adapter_commit"])
        self.assertEqual(inputs["donor_image_id"], lineage["donor_image_id"])
        self.assertEqual(inputs["donor_image_digest"],
                         attested["donor_image_sha256"])
        self.assertEqual(inputs["final_image_id"],
                         attested["final_image_id"])
        self.assertEqual(inputs["final_image_digest"],
                         "sha256:" + lineage["final_image_sha256"])
        self.assertEqual(inputs["spades_core_sha256"],
                         lineage["spades_core_sha256"])
        self.assertEqual(inputs["cpp_functions_sha256"],
                         lineage["cpp_functions_sha256"])
        verified = request["independent_image_verification"]
        self.assertTrue(verified["final_image_present"])
        self.assertTrue(verified["donor_image_present"])
        self.assertTrue(verified["donor_layers_are_exact_prefix_of_final"])
        self.assertNotIn("donor_layers_are_exact_suffix_of_final", verified)
        self.assertEqual(verified["layer_counts"], {"donor": 35, "final": 40})
        self.assertEqual(verified["final_image_size_bytes"],
                         attested["final_image_size"])
        self.assertEqual(verified["in_image_sha256"]["/opt/spades/bin/spades-core"],
                         lineage["spades_core_sha256"])
        self.assertEqual(verified["in_image_sha256"]["/opt/spades/bin/spades.py"],
                         attested["spades_py_sha256"])
        self.assertEqual(
            verified["in_image_sha256"]["unicycler/cpp_functions.so"],
            lineage["cpp_functions_sha256"])

        command = request["canary_command"]
        self.assertEqual(command["mode"], "pilot")
        self.assertEqual(command["resource_bounds"]["reserve_bytes"], 0)
        self.assertEqual(command["resource_bounds"]["max_wall_seconds"],
                         canary["max_wall_seconds"])
        self.assertEqual(
            command["resource_bounds"]["max_sampled_process_tree_rss_bytes"],
            canary["max_sampled_process_tree_rss_bytes"])
        argv = command["raw_argv_template"]
        self.assertEqual(argv[:7], ["podman", "run", "--rm", "--pull=never",
                                    "--userns=host", "--cpus=2", "--name"])
        self.assertEqual(argv.count("{final_image_id}"), 1)
        self.assertEqual(argv[argv.index("{final_image_id}") + 1:],
                         ["/ivanka-timer.py", "/results/timing.json",
                          "micall", "analyze", "sample",
                          "/reads/{r1_name}", "/reads/{r2_name}", "/results",
                          "--denovo", "--keep_scratch", "--all_projects"])
        # The launcher owns the CID file, memory cap and network isolation.
        for injected in ("--cidfile", "--memory", "--network", "--net"):
            self.assertFalse(any(token == injected or
                                 token.startswith(injected + "=")
                                 for token in argv))
        for case in command["verified_cases"].values():
            self.assertRegex(case["alias"], r"\APX-[RH][0-9]{3}\Z")
            for digest in case["input_sha256"].values():
                self.assertRegex(digest, r"\A[a-f0-9]{64}\Z")
        self.assertEqual(command["verified_cases"]["physical"]["selection"],
                         "prior_failed_physical")
        self.assertEqual(command["verified_cases"]["synthetic"]["selection"],
                         "first_untouched_synthetic")
        self.assertEqual(command["verified_cases"]["physical"]["alias"],
                         "PX-R001")
        self.assertEqual(command["verified_cases"]["physical"]["source_id"],
                         "101802AMIDI-MidHCV_S94")
        self.assertEqual(
            command["verified_cases"]["physical"]["input_sha256"],
            {"R1": "680e9daf815205f166731de6b986bce3a67a1f4a83fee5dffce6b0bb7dd41862",
             "R2": "95717103a1462813a1e05bda79b75e82f165976c62b8fd7d178cb69ca39f468f"})
        self.assertEqual(
            command["verified_cases"]["physical"]["prior_receipt_sha256"],
            "82ab1450491a54a60714b121abfb8fcbe7d2e007340123e8dcecec5d8f79981f")
        self.assertEqual(command["verified_cases"]["synthetic"]["alias"],
                         "PX-H413")
        self.assertEqual(command["verified_cases"]["synthetic"]["source_id"],
                         "strand_bias-s012")
        self.assertEqual(
            command["verified_cases"]["synthetic"]["input_sha256"],
            {"R1": "03e3b127e7a95bec729376e61084ffcbd0fcba741ca8f7490f208f74b7c87aff",
             "R2": "9bd59519053234fde09dcdcf7999726ec9be550faea6e5ab15364cf96a9a20b6"})
        self.assertIn("observational", command["verified_cases"]["synthetic"]
                      ["note"])
        self.assertIn("re-derived", command["case_selection"])
        self.assertNotIn("not selected by score, truth, contig content or prior outcome",
                         command["case_selection"])

        attempt = request["admission_attempt"]
        self.assertTrue(attempt["attempted"])
        self.assertFalse(attempt["executed"])
        self.assertIn("BlockingIOError", attempt["exception"])
        self.assertIn("launch.py:28", attempt["location"])
        self.assertTrue(attempt["side_effects"].startswith("none"))
        self.assertTrue(request["single_next_action"].strip())
        self.assertIsNone(plan.FORBIDDEN.search(
            UNICYCLER_CANARY_ADMISSION_REQUEST.read_text()))

    def test_frozen_pin_baseline_and_recipe_args_drift_is_rejected(self):
        def pin(document, tool):
            next(r for r in document["builds"]
                 if r["id"] == tool)["adapter_commit"] = "0" * 40

        def baseline(document, tool):
            next(r for r in document["builds"]
                 if r["id"] == tool)["common_baseline_commit"] = "2" * 40

        def recipe_arg(document, tool):
            row = next(r for r in document["builds"] if r["id"] == tool)
            row["recipe_args"][sorted(row["recipe_args"])[0]] = "f" * 64

        for tool in EXPECTED:
            changes = [pin, baseline]
            if self.rows[tool]["recipe_args"]:
                changes.append(recipe_arg)
            for change in changes:
                with self.subTest(tool=tool, change=change.__name__):
                    self.check_mutant(lambda d, t=tool, c=change: c(d, t))

    def test_px_b_render_binds_donor_image_and_rejects_unconsumed_digests(self):
        # Unicycler and Tadpole take their native tools from the donor image;
        # their adapter recipes consume no tool-binary build arg. A digest
        # supplied for one of them must fail closed instead of being silently
        # dropped from the rendered command.
        extra = {"ASSEMBLER_TOOL_IMAGE": "sha256:" + "1" * 64,
                 "TOOL_IMAGE_ID": "2" * 64}
        for tool in ("unicycler", "tadpole"):
            with self.subTest(tool=tool):
                command = plan.render(
                    self.document, tool, None, None, "/adapter",
                    str(plan.REGISTRY), extra)
                joined = " ".join(command)
                self.assertIn("MICALL_BASE_COMMIT=" + CLINICAL_MASTER, joined)
                self.assertIn("MICALL_SOURCE_COMMIT="
                              + self.rows[tool]["adapter_commit"], joined)
                self.assertNotIn("TOOL_BINARY_SHA256", joined)
                for values, positional in (
                        ({**extra, "SPADES_BINARY_SHA256": "3" * 64}, None),
                        ({**extra, "TOOL_BINARY_SHA256": "3" * 64}, None),
                        (extra, "4" * 64)):
                    with self.subTest(values=sorted(values),
                                      positional=positional):
                        with self.assertRaises(ValueError):
                            plan.render(self.document, tool, None, positional,
                                        "/adapter", str(plan.REGISTRY), values)
        with self.assertRaises(ValueError):
            plan.render(self.document, "ray", None, "4" * 64, "/adapter",
                        str(plan.REGISTRY),
                        {**extra, "TOOL_BINARY_SHA256": "5" * 64})

    def test_ray_lineage_bytes_match_staged_fixtures(self):
        lineage = json.loads(plan.FROZEN_LINEAGE["ray"].read_text())
        self.assertEqual(lineage["adapter_parent"],
                         "8458f9e5d34c39a6694b1fb6a40e055d7ce89553")
        self.assertEqual(lineage["clinical_master"],
                         "8458f9e5d34c39a6694b1fb6a40e055d7ce89553")
        fixtures = (plan.FROZEN_LINEAGE["ray"].parent
                    / "fixtures" / "frozen-ray")
        for name, expected in lineage["staged_file_sha256"].items():
            with self.subTest(file=name):
                blob = (fixtures / name).read_bytes()
                self.assertEqual(hashlib.sha256(blob).hexdigest(), expected)
        args = self.rows["ray"]["recipe_args"]
        staged = lineage["staged_file_sha256"]
        self.assertEqual(args["MICALL_ADAPTER_SHA256"],
                         staged["benchmark_assembler.py"])
        self.assertEqual(args["MICALL_DENOVO_SHA256"], staged["denovo.py"])
        self.assertEqual(args["CONTAINERFILE_SHA256"],
                         staged["Containerfile.assembler-bench"])
        self.assertIn("TOOL_BINARY_SHA256",
                      self.rows["ray"]["required_placeholders"])
        self.assertIsNone(lineage["donor_image_id"])
        self.assertIsNone(lineage["final_image_sha256"])
        self.assertFalse(
            lineage["existing_image_evidence"]["exact_committed_recipe_match"])

    def test_ray_rendered_build_requires_the_attested_binary_digest(self):
        binary = "3e93abc529fc9120cfbf97459049b8d0ac6794bc60918862cf61a85d1b5fbd86"
        with self.assertRaises(ValueError):
            plan.render(self.document, "ray", None, None, "/adapter",
                        str(plan.REGISTRY),
                        {"ASSEMBLER_TOOL_IMAGE": "sha256:" + "1" * 64,
                         "TOOL_IMAGE_ID": "2" * 64})
        command = plan.render(
            self.document, "ray", None, binary, "/adapter", str(plan.REGISTRY),
            {"ASSEMBLER_TOOL_IMAGE": "sha256:" + "1" * 64,
             "TOOL_IMAGE_ID": "2" * 64})
        self.assertIn("TOOL_BINARY_SHA256=" + binary, command)

    def test_ray_pin_baseline_and_recipe_args_drift_is_rejected(self):
        def pin(document):
            next(r for r in document["builds"]
                 if r["id"] == "ray")["adapter_commit"] = "0" * 40

        def baseline(document):
            next(r for r in document["builds"]
                 if r["id"] == "ray")["common_baseline_commit"] = "2" * 40

        def recipe_arg(document):
            next(r for r in document["builds"]
                 if r["id"] == "ray")["recipe_args"][
                     "MICALL_DENOVO_SHA256"] = "f" * 64

        for change in (pin, baseline, recipe_arg):
            with self.subTest(change=change.__name__):
                self.check_mutant(change)

    def test_skesa_rendered_build_requires_the_attested_binary_digest(self):
        row = self.rows["skesa"]
        extra = {"ASSEMBLER_TOOL_IMAGE": "sha256:" + "1" * 64,
                 "TOOL_IMAGE_ID": "2" * 64}
        command = plan.render(self.document, "skesa", None,
                              "4" * 64, "/tmp/adapter", str(plan.REGISTRY),
                              extra)
        joined = " ".join(command)
        self.assertIn("TOOL_BINARY_SHA256=" + "4" * 64, joined)
        self.assertIn("MICALL_ADAPTER_SHA256="
                      + row["recipe_args"]["MICALL_ADAPTER_SHA256"], joined)
        self.assertIn("MICALL_DENOVO_SHA256="
                      + row["recipe_args"]["MICALL_DENOVO_SHA256"], joined)
        with self.assertRaises(ValueError):
            plan.render(self.document, "skesa", None, None,
                        "/tmp/adapter", str(plan.REGISTRY), extra)
        # A frozen recipe never reads a base image digest, so supplying one
        # must fail instead of being silently dropped.
        with self.assertRaises(ValueError):
            plan.render(self.document, "skesa", "sha256:" + "3" * 64,
                        "4" * 64, "/tmp/adapter", str(plan.REGISTRY), extra)

    def test_non_frozen_render_rejects_an_override(self):
        # No current explorer uses the non-frozen branch, so exercise it with
        # one synthetic row: an extra value may fill its own placeholder but
        # must never replace a validated argument.
        row = {"id": "custom",
               "required_placeholders": ["ADAPTER_CHECKOUT",
                                         "BASE_IMAGE_DIGEST", "EXTRA_ATTESTED",
                                         "REGISTRY_PATH", "TOOL_BINARY_SHA256"],
               "command_template": ["podman", "build", "{ADAPTER_CHECKOUT}",
                                    "{BASE_IMAGE_DIGEST}", "{EXTRA_ATTESTED}",
                                    "{REGISTRY_PATH}", "{TOOL_BINARY_SHA256}"]}
        document = {"builds": [row]}
        with self.assertRaises(ValueError):
            plan.render(document, "custom", "sha256:" + "3" * 64, "4" * 64,
                        "/tmp/adapter", str(plan.REGISTRY),
                        [("ADAPTER_CHECKOUT", "/elsewhere")])
        command = plan.render(document, "custom", "sha256:" + "3" * 64,
                              "4" * 64, "/tmp/adapter", str(plan.REGISTRY),
                              {"EXTRA_ATTESTED": "attested"})
        self.assertIn("attested", command)

    def test_no_tool_keeps_the_retired_fork_recipe(self):
        # The eeca0381 fork lineage is historical: every current explorer
        # builds a frozen-8458f9e5 donor recipe, including SAVAGE.
        for tool, row in self.rows.items():
            with self.subTest(tool=tool):
                self.assertEqual(row["recipe"],
                                 "Containerfile.assembler-bench")
                self.assertEqual(row["common_baseline_commit"],
                                 CLINICAL_MASTER)
                joined = " ".join(row["command_template"])
                self.assertNotIn("FORK_BASE_IMAGE", joined)
                self.assertNotIn("MICALL_FORK_SOURCE_COMMIT", joined)
                self.assertIn("ASSEMBLER_TOOL_IMAGE={ASSEMBLER_TOOL_IMAGE}",
                              joined)


class TestBlockedSourceDispositions(unittest.TestCase):
    """A blocked original tool cannot drift from its documented evidence.

    The registry is the machine-readable authority for a source-only
    infeasibility, while docs/bench records the exact source facts an auditor
    would otherwise have to re-derive. Bind them so a later edit cannot
    quietly weaken a blocker, retarget its replacement, or leave the prose
    pointing at a different pin or a truncated digest.
    """

    DOC = (Path(plan.__file__).resolve().parents[2] / "docs" / "bench"
           / "px-source-infeasibility-vicuna-20261210.md")

    def setUp(self):
        registry = json.loads(plan.REGISTRY.read_text())
        self.blocked = {row["id"]: row
                        for row in registry["blocked_original_candidates"]}
        self.candidates = {row["id"]: row for row in registry["candidates"]}
        self.doc = self.DOC.read_text()

    def test_document_records_the_registry_pin_and_replacement(self):
        vicuna = self.blocked["vicuna"]
        self.assertEqual(vicuna["status"], "source-only-infeasible")
        self.assertIn("source-only-infeasible", self.doc)
        self.assertIn(vicuna["source_commit"], self.doc)
        self.assertIn(vicuna["replacement"], self.doc)

    def test_replacement_is_a_registered_licensed_candidate(self):
        replacement = self.candidates[self.blocked["vicuna"]["replacement"]]
        self.assertEqual(replacement["replaces_blocked"], "vicuna")
        self.assertIsNotNone(replacement.get("source_license"))
        self.assertIsNotNone(replacement.get("license_path"))

    def test_document_explains_every_recorded_blocker(self):
        # The registry records two independent blockers: no redistribution
        # grant and no contig FASTA contract. The prose must still argue
        # both, not only the one that is easiest to audit.
        reasons = " ".join(self.blocked["vicuna"]["blocked_reasons"]).lower()
        self.assertIn("license", reasons)
        self.assertIn("fastq", reasons)
        doc = self.doc.lower()
        self.assertIn("redistribution", doc)
        self.assertTrue("license" in doc or "licence" in doc)
        self.assertIn("fasta", doc)
        self.assertIn("fastq", doc)

    def test_document_digests_are_complete_and_distinct(self):
        # 40-hex identifies a commit or tree, 64-hex a sha256. A truncated or
        # duplicated digest would read like evidence but identify nothing.
        commits = set(re.findall(r"\b[a-f0-9]{40}\b", self.doc))
        digests = set(re.findall(r"\b[a-f0-9]{64}\b", self.doc))
        self.assertIn(self.blocked["vicuna"]["source_commit"], commits)
        # The pin and the pinned tree are both recorded, and are not equal.
        self.assertGreaterEqual(len(commits), 2)
        self.assertGreaterEqual(len(digests), 3)
        self.assertNotRegex(self.doc, r"\b[a-f0-9]{63}\b")
        self.assertNotRegex(self.doc, r"\b[a-f0-9]{65}\b")


class TestVicunaExecutablePlan(unittest.TestCase):
    """The VICUNA plan stays a plan: verified pin, no invented build or contig.

    The plan records source identity that can be re-derived from upstream, the
    exhaustive history result that closes the re-pin option, and the two
    founder decisions that alone can unblock a build. Bind it to the registry
    pin and to the decision memo so neither can drift silently.
    """

    PLAN_DIR = _REPO / "docs" / "bench" / "px-vicuna-plan-20261215"
    README = PLAN_DIR / "README.md"
    MEMO = _REPO / "docs" / "bench" / "px-vicuna-license-contract-decision-20261211.md"

    def setUp(self):
        self.plan = json.loads((self.PLAN_DIR / "plan.json").read_text())
        self.text = ((self.PLAN_DIR / "plan.json").read_text()
                     + self.README.read_text())
        registry = json.loads(plan.REGISTRY.read_text())
        self.vicuna = next(row for row in registry["blocked_original_candidates"]
                           if row["id"] == "vicuna")

    def test_plan_identity_is_the_registry_pin_and_blocker(self):
        self.assertEqual(self.plan["schema"],
                         "ivanka.exploratory.vicuna-plan.v1")
        self.assertTrue(self.plan["status"].startswith("source-only"))
        self.assertEqual(self.plan["claim"], "plan-only-no-build-no-run")
        source = self.plan["source"]
        self.assertEqual(source["commit"], self.vicuna["source_commit"])
        self.assertEqual(source["repo"], self.vicuna["source_repo"])
        registry = self.plan["registry"]
        self.assertEqual(registry["current_status"], self.vicuna["status"])
        self.assertEqual(registry["replacement"], self.vicuna["replacement"])

    def test_digests_are_complete_and_distinct(self):
        source = self.plan["source"]
        for value in (source["commit"], source["tree"]):
            self.assertRegex(value, r"\A[a-f0-9]{40}\Z")
        self.assertNotEqual(source["commit"], source["tree"])
        digests = [source["tarball_sha256"],
                   *source["key_file_sha256"].values()]
        for value in digests:
            self.assertRegex(value, r"\A[a-f0-9]{64}\Z")
        self.assertEqual(len(set(digests)), len(digests))
        # The bioconda recipe must ship the same tarball this plan pins.
        self.assertEqual(source["bioconda_recipe"]["source_sha256"],
                         source["tarball_sha256"])
        self.assertEqual(source["file_count"], 30)
        # No truncated digest may read like evidence anywhere in the plan.
        self.assertNotRegex(self.text, r"\b[a-f0-9]{63}\b")
        self.assertNotRegex(self.text, r"\b[a-f0-9]{65}\b")

    def test_history_scan_leaves_no_contig_writer(self):
        scan = self.plan["history_scan"]
        self.assertEqual(scan["contig_fasta_writer_revisions"], [])
        self.assertGreaterEqual(scan["commits"], 12)
        self.assertIn("re-pin", scan["conclusion"])
        behavior = self.plan["native_behavior_at_pin"]
        self.assertIs(behavior["contig_writer"], False)
        self.assertTrue(all("FASTQ" in item for item in behavior["final_outputs"]))
        self.assertEqual(set(behavior["fasta_inputs_not_to_be_supplied"]),
                         {"-fa", "-trm_vecfa"})
        self.assertIsNone(self.plan["adapter_plan"]["contig_output"])

    def test_build_plan_invents_no_binary_or_dependency(self):
        build = self.plan["build_plan"]
        self.assertEqual(build["external_libraries"], [])
        self.assertIn("g++", build["recommended_command"])
        self.assertIn("-fopenmp", build["recommended_command"])
        self.assertIsNone(build["binary_sha256"])

    def test_founder_questions_are_exact_and_still_open(self):
        decisions = {item["id"]: item
                     for item in self.plan["founder_decisions"]}
        self.assertEqual(set(decisions), {"Q1", "Q2"})
        # The memo hard-wraps prose, so compare on normalized whitespace.
        memo = " ".join(self.MEMO.read_text().split())
        for item in decisions.values():
            self.assertEqual(item["status"], "open")
            self.assertGreaterEqual(len(item["options"]), 2)
            # The memo is the prose authority; the plan must quote it exactly.
            self.assertIn(" ".join(item["question"].split()), memo)

    def test_registry_advancement_needs_a_roster_decision(self):
        registry = self.plan["registry"]
        self.assertEqual(registry["stages"], ["source-pinned", "image-pinned",
                                              "pilot", "benchmarked"])
        self.assertIs(registry["candidate_roster_change_required"], True)
        self.assertEqual(set(registry["stage_evidence"]),
                         set(registry["stages"]))

    def test_plan_is_portable(self):
        self.assertNotRegex(self.text, r"/workspace/|/home/|/tmp/opencode/")


class TestRenderCommandLine(unittest.TestCase):
    """The admitted adapter build is rendered from real donor identity only."""

    DONOR_DIGEST = ("sha256:dd2a544ac22c7ddbd26db7ef48fbf8cb1adb85633ac95f78"
                    "bda6997526a12069")
    DONOR_IMAGE_ID = ("c736c0c3607002a0198db0bdd9eb36fe2ec7af0b450b4debd238"
                      "0d3affc8b65e")

    def render(self, *extra):
        out = io.StringIO()
        with redirect_stdout(out):
            cli.main(["render", "--tool", "tadpole",
                      "--assembler-tool-image", self.DONOR_DIGEST,
                      "--tool-image-id", self.DONOR_IMAGE_ID,
                      "--adapter-checkout", str(_REPO),
                      "--registry-path", str(plan.REGISTRY), *extra])
        return out.getvalue()

    def test_render_cli_materializes_a_frozen_tool_build(self):
        # A frozen tool consumes the donor digest and image ID, not a tool
        # binary digest; the rendered argv must bind exactly what it was given.
        command = self.render()
        self.assertIn("ASSEMBLER_TOOL_IMAGE=" + self.DONOR_DIGEST, command)
        self.assertIn("TOOL_IMAGE_ID=" + self.DONOR_IMAGE_ID, command)
        self.assertIn(str(_REPO), command)
        self.assertNotIn("TOOL_BINARY_SHA256", command)

    def test_render_cli_rejects_values_the_recipe_does_not_consume(self):
        # A caller must never believe a build was bound to a digest that the
        # rendered command drops, so unknown values fail closed.
        with self.assertRaises(ValueError):
            self.render("--extra", "SPADES_CORE_SHA256=" + "a" * 64)
        with self.assertRaises(ValueError):
            self.render("--tool-binary-sha256", "a" * 64)
        with self.assertRaises(ValueError):
            self.render("--base-image-digest", "sha256:" + "a" * 64)

    def test_render_cli_rejects_a_missing_donor(self):
        out = io.StringIO()
        with self.assertRaises(ValueError), redirect_stdout(out):
            cli.main(["render", "--tool", "tadpole",
                      "--adapter-checkout", str(_REPO),
                      "--registry-path", str(plan.REGISTRY)])
        self.assertEqual(out.getvalue(), "")


class TestPinnedRecipeAudit(unittest.TestCase):
    """The operator audit checks each pin against the source it guards."""

    def test_each_recorded_field_is_checked_against_its_guarded_source(self):
        recipe = {"adapter_commands_sha256": "a" * 64,
                  "adapter_dispatch_sha256": "b" * 64,
                  "adapter_denovo_sha256": None}
        blobs = {"micall/core/benchmark_assembler.py": "a" * 64,
                 "micall/tests/test_benchmark_assembler.py": "b" * 64}
        seen = []

        def read(commit, path):
            seen.append((commit, path))
            return blobs[path]

        self.assertEqual(
            audit_pinned_recipes.audit_recipe("tool", recipe, "c" * 40, read),
            [])
        self.assertEqual(seen, [
            ("c" * 40, "micall/core/benchmark_assembler.py"),
            ("c" * 40, "micall/tests/test_benchmark_assembler.py")])

        recipe["adapter_dispatch_sha256"] = "d" * 64
        self.assertEqual(
            audit_pinned_recipes.audit_recipe("tool", recipe, "c" * 40, read),
            ["tool adapter_dispatch_sha256 expected %s got %s"
             % ("d" * 64, "b" * 64)])

    def test_committed_audit_fields_all_have_a_guarded_source(self):
        document = json.loads((_REPO / "benchmarks" / "exploratory_builds"
                               / "recipe_audit.json").read_text())
        recorded = {name for recipe in document["recipes"].values()
                    for name, value in recipe.items()
                    if name.startswith("adapter_") and value is not None}
        self.assertTrue(recorded)
        self.assertLessEqual(
            recorded,
            {name for name, _ in audit_pinned_recipes.AUDITED_SOURCES})


class TestAdapterBranchRefs(unittest.TestCase):
    def test_every_pin_resolves_and_every_observation_is_a_pin(self):
        document = json.loads((_REPO / "benchmarks" / "assembler_bench"
                               / "adapter_branch_refs.json").read_text())
        for commit, pin in document["pins"].items():
            self.assertRegex(commit, r"\A[0-9a-f]{40}\Z")
            self.assertRegex(pin["branch"], r"\Abench/[A-Za-z0-9_./-]+\Z")
            self.assertEqual(
                adapter_branch_refs.branch_for(pin["id"], commit), pin["branch"])
        for observation in document["additional_observations"]:
            self.assertEqual(document["pins"].get(observation["commit"]), {
                "branch": observation["branch"], "id": observation["id"]})
            self.assertEqual(observation["method"],
                             "git ls-remote --heads; exact adapter commit equality")


if __name__ == "__main__":
    unittest.main()
