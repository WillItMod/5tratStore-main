"""Reject expanded qualification, substituted images and changed original proof."""
import copy
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mux_local_ai_umbrel_087_evidence as gate


def row(channel="DEV"):
    return {"channel": channel, "version": "0.9.87" + ("-dev" if channel == "DEV" else ""),
            "source": copy.deepcopy(gate.SOURCE), "imageRef": gate.IMAGE_REFS[channel],
            "localAIImageRef": gate.LOCAL_AI_IMAGE_REF, "platforms": copy.deepcopy(gate.PLATFORM_PINS[channel]),
            "localAIPlatforms": copy.deepcopy(gate.LOCAL_AI_PLATFORMS),
            "publication": copy.deepcopy(gate.PUBLICATIONS[channel])}


class RetainedEvidenceTests(unittest.TestCase):
    def test_both_actual_current_channels_have_bounded_source_and_artifact_proof(self):
        for channel in ("DEV", "MAIN"):
            with self.subTest(channel=channel):
                proof = gate.validate(ROOT, row(channel))
                self.assertFalse(proof["qualificationScope"]["allArchitectureInferencePerformanceAccepted"])
                self.assertFalse(proof["qualificationScope"]["retainedNativeSmokeRelabelledAsUmbrel"])
                self.assertEqual(proof["source"]["sourceRevision"], gate.SOURCE["sourceRevision"])

    def test_image_source_companion_and_architecture_substitution_are_rejected(self):
        mutations = (
            lambda x: x.update(imageRef=gate.IMAGE_REFS["MAIN"]),
            lambda x: x.update(localAIImageRef=x["localAIImageRef"].replace("0.1.11", "0.1.9")),
            lambda x: x["source"].update(sourceRevision="a" * 40),
            lambda x: x["platforms"].pop("arm64"),
            lambda x: x["localAIPlatforms"]["amd64"].update(configDigest="sha256:" + "0" * 64),
        )
        for mutate in mutations:
            changed = row()
            mutate(changed)
            with self.subTest(change=changed), self.assertRaisesRegex(AssertionError, "own exact evidence"):
                gate.validate(ROOT, changed)

    def _changed_proof(self, mutate, expected):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            records = root / "release-records"
            records.mkdir()
            for original in (ROOT / "release-records").glob("mux-087-*.json"):
                shutil.copyfile(original, records / original.name)
            current = row()
            proof = gate.referenced(root, current["publication"])
            mutate(root, proof)
            raw = (json.dumps(proof, indent=2, sort_keys=True) + "\n").encode()
            (root / current["publication"]["path"]).write_bytes(raw)
            current["publication"]["sha256"] = gate.sha256(raw)
            # Bypass only the outer immutable receipt lock so these tests reach
            # the independent semantic/source/raw-graph requirements beneath it.
            with patch.dict(gate.PUBLICATIONS, {"DEV": current["publication"]}):
                with self.assertRaisesRegex(AssertionError, expected):
                    gate.validate(root, current)

    def test_native_or_model_free_receipts_cannot_be_relabelled_as_full_qualification(self):
        for field, value in (("allArchitectureInferencePerformanceAccepted", True),
                             ("retainedNativeSmokeRelabelledAsUmbrel", True),
                             ("historical085QualificationTransferred", True),
                             ("newModelInferenceInvocations", 25)):
            with self.subTest(field=field):
                self._changed_proof(lambda root, proof: proof["qualificationScope"].update({field: value}),
                                    "expanded runtime/inference qualification")

    def test_original_source_proof_cannot_be_replaced_by_another_commit(self):
        self._changed_proof(lambda root, proof: proof["sourceProof"].update(commit="a" * 40),
                            "immutable original release-proof source")

    def test_rehashing_a_changed_original_native_smoke_still_fails_its_source_manifest(self):
        def mutate(root, proof):
            reference = proof["sourceProof"]["retainedFiles"]["app/amd64-smoke.json"]
            body = gate.referenced(root, reference)
            body["modelInference"] = True
            raw = (json.dumps(body) + "\n").encode()
            (root / reference["path"]).write_bytes(raw)
            reference["sha256"] = gate.sha256(raw)
        self._changed_proof(mutate, "Original retained source proof was relabelled")

    def test_current_layer_inspection_must_correlate_to_every_raw_runtime_layer(self):
        def mutate(root, proof):
            reference = proof["currentLayerProtection"]
            audits = gate.referenced(root, reference)
            audits["DEV-amd64"]["layers"][0]["diffId"] = "sha256:" + "0" * 64
            raw = (json.dumps(audits) + "\n").encode()
            (root / reference["path"]).write_bytes(raw)
            reference["sha256"] = gate.sha256(raw)
        self._changed_proof(mutate, "Inspected layer identities")

    def test_changed_public_config_cannot_be_admitted_with_a_rehashed_reference(self):
        def mutate(root, proof):
            reference = proof["imageGraph"]["application"]["platforms"]["amd64"]["configuration"]
            config = gate.referenced(root, reference)
            config["config"]["User"] = "0:0"
            raw = json.dumps(config).encode()
            (root / reference["path"]).write_bytes(raw)
            reference["sha256"] = gate.sha256(raw)
        self._changed_proof(mutate, "reviewed public runtime manifest/config identities")

    def test_current_smoke_refuses_substituted_images_and_native_amd64_relabelling(self):
        for field, value in (("imageConfigDigest", "sha256:" + "0" * 64),
                             ("execution", "native-amd64"),
                             ("healthVersion", "0.9.85-dev")):
            def mutate(root, proof):
                reference = proof["currentOperatorSmoke"]
                smoke = gate.referenced(root, reference)
                observed = next(item for item in smoke["rows"]
                                if item["channel"] == "DEV" and item["architecture"] == "amd64")
                observed[field] = value
                raw = (json.dumps(smoke) + "\n").encode()
                (root / reference["path"]).write_bytes(raw)
                reference["sha256"] = gate.sha256(raw)
            with self.subTest(field=field):
                self._changed_proof(mutate, "actual execution architecture")

    def test_current_smoke_requires_auth_isolation_cleanup_and_zero_model_actions(self):
        for field, value in (("unauthenticatedPlatformStatus", 200), ("paidRoutingLicenceRequired", False),
                             ("network", "bridge"), ("cleanupComplete", False),
                             ("modelInferenceInvocations", 1)):
            def mutate(root, proof):
                reference = proof["currentOperatorSmoke"]
                smoke = gate.referenced(root, reference)
                smoke["rows"][0][field] = value
                raw = (json.dumps(smoke) + "\n").encode()
                (root / reference["path"]).write_bytes(raw)
                reference["sha256"] = gate.sha256(raw)
            with self.subTest(field=field):
                self._changed_proof(mutate, "isolated auth/licence boundary")

    def test_model_free_current_smoke_cannot_claim_live_install_or_full_inference(self):
        def mutate(root, proof):
            reference = proof["currentOperatorSmoke"]
            smoke = gate.referenced(root, reference)
            smoke["liveUmbrelInstallationQualified"] = True
            raw = (json.dumps(smoke) + "\n").encode()
            (root / reference["path"]).write_bytes(raw)
            reference["sha256"] = gate.sha256(raw)
        self._changed_proof(mutate, "isolated operator-only scope")

    def test_evidence_paths_refuse_escape_symlinks_and_changed_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            records = root / "release-records"
            records.mkdir()
            body = b'{"ok":true}\n'
            path = records / "mux-087-test.json"
            path.write_bytes(body)
            reference = {"path": "release-records/mux-087-test.json", "sha256": gate.sha256(body)}
            self.assertEqual(gate.referenced(root, reference), {"ok": True})
            for unsafe in ("../mux-087-test.json", "/tmp/mux-087-test.json", "release-records/../mux-087-test.json"):
                with self.subTest(path=unsafe), self.assertRaises(AssertionError):
                    gate.referenced(root, {**reference, "path": unsafe})
            path.unlink()
            other = records / "mux-087-other.json"
            other.write_bytes(body)
            path.symlink_to(other)
            with self.assertRaisesRegex(AssertionError, "regular file"):
                gate.referenced(root, reference)
            path.unlink()
            path.write_text("{}\n")
            with self.assertRaisesRegex(AssertionError, "bytes changed"):
                gate.referenced(root, reference)


if __name__ == "__main__":
    unittest.main()
