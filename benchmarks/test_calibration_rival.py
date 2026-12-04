import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from benchmarks.expanded import calibration_rival as cr
from benchmarks.weighted_alignment import ROSTER


class CalibrationRivalTests(unittest.TestCase):
    def test_pinned_roster_and_image_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tool, commit, image = "spades", "b"*40, "a"*64
            roster = {t: hashlib.sha256(t.encode()).hexdigest() for t in ROSTER}
            roster[tool] = image
            doc = {"baseline_commit": cr.BASELINE, "source_repository": "repo",
                   "images": {t: {"image_sha256": i, "baseline_commit": cr.BASELINE,
                                  "source_commit": commit, "assembler_sha256": "c"*64}
                              for t, i in roster.items()}}
            att, images = root/"att.json", root/"images.json"
            att.write_text(json.dumps(doc))
            images.write_text(json.dumps(roster))
            sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
            labels = {"org.opencontainers.image.revision": commit,
                      "org.opencontainers.image.source": "repo",
                      "org.ottojung.micall.assembler": tool,
                      "org.ottojung.micall.frozen-upstream-master": cr.BASELINE}
            def inspect(i, fmt):
                self.assertEqual(i, image)
                return (0, image if fmt == "{{.Id}}" else json.dumps(labels))
            with patch.object(cr, "ATTESTATION_SHA256", sha(att)), patch.object(cr, "IMAGE_MANIFEST_SHA256", sha(images)):
                kwargs = dict(attestation=att, digest=sha(att), inspect=inspect, images=images)
                result = cr.verify_rival(tool, image, commit, **kwargs)
                self.assertEqual(result["kind"], "frozen_calibration_comparator")
                self.assertEqual(result["image_digest"], image)
                for bad in (("ivanka",image,commit), (tool,"f"*64,commit), (tool,image,"f"*40)):
                    with self.assertRaises(ValueError):
                        cr.verify_rival(*bad, **kwargs)
                labels["org.ottojung.micall.assembler"] = "megahit"
                with self.assertRaises(ValueError):
                    cr.verify_rival(tool, image, commit, **kwargs)
                labels["org.ottojung.micall.assembler"] = tool
                att.write_text("{}")
                with self.assertRaises(ValueError):
                    cr.verify_rival(tool, image, commit, **kwargs)

    def test_px_attestation_preserves_manifest_and_local_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            tool, commit, adapter = "unicycler", "a"*40, "b"*40
            bound, local, native = "c"*64, "d"*64, "e"*64
            def write(name, obj):
                p = root/name
                p.write_text(json.dumps(obj))
                return hashlib.sha256(p.read_bytes()).hexdigest()
            receipt_sha = write("receipt.json", {"native_binary_sha256":native})
            labels = {"org.opencontainers.image.revision":adapter,
                      "org.opencontainers.image.source":"https://github.com/ottojung/MiCall",
                      "org.ottojung.micall.assembler":tool,
                      "org.ottojung.micall.frozen-upstream-master":cr.BASELINE,
                      "org.ottojung.micall.integration-mode":"single-assembler-frozen-clinical"}
            registry = {"adapter_baseline_commit":cr.BASELINE,
                        "policy":{"frozen_seven_manifest_sha256":cr.IMAGE_MANIFEST_SHA256},
                        "adapter_branch_commits":{tool:adapter},
                        "candidates":[{"id":tool,"status":"pilot","source_commit":commit,
                                       "image_sha256":bound,"image_evidence":{
                                           "path":str(root/"receipt.json"),"sha256":receipt_sha}}]}
            registry_sha = write("registry.json", registry)
            inventory_sha = write("inventory.json", {
                "schema":"ivanka.px.image-cutover-preflight.v1","ok":True,
                "storage":{"graphroot":"/workspace/ivanka-exploratory-podman-20261121/store"},
                "images":{t:{"bound":bound,"local_id":local} for t in cr.px.EXPERIMENTAL}})
            row = {"source_commit":commit,"adapter_commit":adapter,
                   "bound_image_sha256":bound,"local_image_id":local,
                   "image_receipt_sha256":receipt_sha,"native_binary_sha256":native,
                   "labels":labels}
            sha = write("attestation.json", {
                "schema":"ivanka.p1.px-calibration-attestation.v1","qualification_claim":False,
                "baseline_commit":cr.BASELINE,"frozen_seven_manifest_sha256":cr.IMAGE_MANIFEST_SHA256,
                "registry_path":str(root/"registry.json"),"registry_sha256":registry_sha,
                "inventory_sha256":inventory_sha,"images":{t:row for t in cr.PX_TOOLS},
                "blocked":["savage-denovo"]})
            path = root/"attestation.json"
            answers = {"{{.Id}}":"sha256:"+local,"{{json .Config.Labels}}":json.dumps(labels),
                       "{{json .RepoDigests}}":json.dumps(["example@sha256:"+bound])}
            def inspect(i, fmt):
                self.assertEqual(i, local)
                return 0, answers[fmt]
            with patch.object(cr,"PX_ATTESTATION",path), patch.object(cr,"PX_ATTESTATION_SHA256",sha), patch.object(cr.px,"checked",return_value=registry):
                args = dict(attestation=path,digest=sha,inspect=inspect)
                result = cr.verify_rival(tool,local,commit,**args)
                self.assertEqual(result["bound_image_sha256"],bound)
                self.assertEqual(result["image_digest"],local)
                self.assertEqual(cr.verify_attested_identity(tool,local,commit,digest=sha),result)
                for bad in ((tool,bound,commit),(tool,local,"f"*40),("savage-denovo",local,commit)):
                    with self.assertRaises(ValueError):
                        cr.verify_rival(*bad,**args)
                for fmt, value in (("{{json .RepoDigests}}","[]"),("{{json .Config.Labels}}","{}"),("{{.Id}}",bound)):
                    previous = answers[fmt]
                    answers[fmt] = value
                    with self.assertRaises(ValueError):
                        cr.verify_rival(tool,local,commit,**args)
                    answers[fmt] = previous
                with self.assertRaises(ValueError):
                    cr.verify_attested_identity(tool,local,commit,digest="0"*64)
                (root/"receipt.json").write_text("{}")
                with self.assertRaises(ValueError):
                    cr.verify_rival(tool,local,commit,**args)
