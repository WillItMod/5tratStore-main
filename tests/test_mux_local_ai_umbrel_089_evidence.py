"""Current raw graph and observed runtime evidence stay locked and bounded."""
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
import mux_local_ai_umbrel_089_evidence as gate
import mux_local_ai_umbrel_089_release as release


def serialized(value):
    return (json.dumps(value, indent=2) + "\n").encode()


class ProtectedEvidenceTests(unittest.TestCase):
    def current(self):
        return copy.deepcopy(release.record(ROOT)[0])

    def test_unfinalized_artifact_claims_are_never_admitted(self):
        with patch.dict(gate.PUBLICATIONS, {"DEV": None}), \
                self.assertRaisesRegex(AssertionError, "not been finalized"):
            gate.validate(ROOT, {"channel": "DEV"})

    def test_actual_current_public_graph_native_binding_and_bounded_operator_smoke(self):
        row = self.current()
        proof = gate.validate(ROOT, row)
        self.assertEqual(proof["scope"], gate.SCOPE)
        self.assertFalse(proof["scope"]["nativeAMD64Qualification"])
        self.assertFalse(proof["scope"]["liveInstallationAcceptance"])
        self.assertEqual(set(proof["platforms"]), {"amd64", "arm64"})

    def rewrite(self, root, reference, mutate):
        value = gate.referenced(root, reference)
        mutate(value)
        raw = serialized(value)
        (root / reference["path"]).write_bytes(raw)
        reference["sha256"] = gate.sha256(raw)

    def changed(self, mutate, expected):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            shutil.copytree(ROOT / "release-records", root / "release-records")
            for path in ROOT.glob("MUX-UMBREL-*.json"):
                shutil.copyfile(path, root / path.name)
            row = self.current()
            proof = gate.referenced(root, row["publication"])
            mutate(root, proof)
            raw = serialized(proof)
            (root / row["publication"]["path"]).write_bytes(raw)
            row["publication"]["sha256"] = gate.sha256(raw)
            # Bypass only the outer reviewed-document hash so independent
            # descriptor, source and observation checks are exercised too.
            with patch.dict(gate.PUBLICATIONS, {row["channel"]: row["publication"]}), \
                    self.assertRaisesRegex(AssertionError, expected):
                gate.validate(root, row)

    def test_image_source_companion_and_platform_substitution_fail_closed(self):
        for key, value in (("imageRef", "unreviewed:latest"), ("source", {}), ("platforms", {}),
                           ("localAIImageRef", "unreviewed:latest"), ("localAIPlatforms", {})):
            row = self.current()
            row[key] = value
            with self.subTest(field=key), self.assertRaises(AssertionError):
                gate.validate(ROOT, row)

    def test_expanded_inference_native_or_live_qualification_is_rejected_after_rehash(self):
        for field, value in (("nativeAMD64Qualification", True), ("liveInstallationAcceptance", True),
                             ("newModelInferenceInvocations", 1), ("physicalMinerActions", 1),
                             ("historicalQualificationTransferred", True)):
            with self.subTest(field=field):
                self.changed(lambda root, proof: proof["scope"].update({field: value}), "bounded scope")

    def test_mutable_raw_config_and_attestation_bytes_fail_descriptor_binding(self):
        for key, mutate in (("configuration", lambda x: x["config"].update(User="0:0")),
                            ("provenance", lambda x: x["subject"][0].update(digest={"sha256": "0" * 64})),
                            ("sbom", lambda x: x["predicate"].update(packages=[]))):
            def change(root, proof):
                self.rewrite(root, proof["platforms"]["amd64"][key], mutate)
            with self.subTest(field=key):
                self.changed(change, "descriptor digest/size mismatch")

    def test_rehashed_receipt_requires_full_layer_protection_and_current_source(self):
        mutations = (
            (lambda x: x.update(sourceRevision="a" * 40), "source/tree"),
            (lambda x: x["protection"].update(noApplicationPythonSources=False), "Complete layer protection"),
            (lambda x: x["protection"]["orderedRootfsDiffIDs"].pop(), "Every protected runtime layer"),
        )
        for mutate, expected in mutations:
            with self.subTest(expected=expected):
                self.changed(lambda root, proof: self.rewrite(root, proof["platforms"]["amd64"]["audit"], mutate), expected)

    def test_current_source_ci_must_have_passed_for_this_exact_revision(self):
        for mutate in (lambda x: x.update(head_sha="a" * 40), lambda x: x.update(conclusion="failure")):
            self.changed(lambda root, proof: self.rewrite(root, proof["sourceCI"], mutate), "current-source hosted CI")

    def test_rehashed_runtime_cannot_change_executed_image_or_claim_native_amd64(self):
        for mutate in (lambda x: x["binding"].update(configDigest="sha256:" + "0" * 64),
                       lambda x: x["execution"].update(mode="native-amd64", nativeTargetExecution=True)):
            self.changed(lambda root, proof: self.rewrite(root, proof["platforms"]["amd64"]["runtime"], mutate),
                         "exact fully audited OCI|AMD64/Rosetta")

    def test_rehashed_runtime_preserves_auth_isolation_cleanup_and_no_miner_actions(self):
        mutations = (
            (lambda x: x["checks"]["operatorAuthentication"].update(unauthenticatedStatus=200), "operator/auth/licensing"),
            (lambda x: x["checks"]["operatorAuthentication"].update(paidRoutingLicenceRequired=False), "operator/auth/licensing"),
            (lambda x: x["isolation"].update(network="bridge"), "isolation and cleanup"),
            (lambda x: x["isolation"].update(hostBindMounts=["/var/run/docker.sock"]), "isolation and cleanup"),
            (lambda x: x["isolation"].update(ownedContainerRemoved=False), "isolation and cleanup"),
            (lambda x: x["limitations"].update(physicalMinerActions=1), "qualification limits"),
            (lambda x: x["limitations"].update(modelInferenceInvocations=1), "qualification limits"),
        )
        for mutate, expected in mutations:
            with self.subTest(expected=expected):
                self.changed(lambda root, proof: self.rewrite(root, proof["platforms"]["amd64"]["runtime"], mutate), expected)

    def test_wrapper_comparison_rejects_config_or_payload_changes_beyond_exact_metadata(self):
        row = self.current()
        proof = gate.referenced(ROOT, row["publication"])
        entry = proof["platforms"]["arm64"]
        audit = gate.referenced(ROOT, entry["audit"])
        config = gate.referenced(ROOT, entry["configuration"])
        for mutate in (lambda x: x["config"].update(User="0:0"),
                       lambda x: x["config"].update(Volumes={"/host": {}}),
                       lambda x: x["config"]["Env"].append("UNREVIEWED_SETTING=1")):
            changed = copy.deepcopy(config)
            mutate(changed)
            with self.subTest(config=changed["config"]), self.assertRaisesRegex(AssertionError, "Wrapper changed native runtime"):
                gate._wrapper(ROOT, entry, audit, changed, "arm64", row["channel"])
        changed = copy.deepcopy(audit)
        changed["protection"]["protectedExecutableSHA256"] = "0" * 64
        with self.assertRaisesRegex(AssertionError, "Wrapper changed the verified compiled payload"):
            gate._wrapper(ROOT, entry, changed, config, "arm64", row["channel"])

    def test_retained_087_artifact_proof_is_required_not_relabelled(self):
        row = self.current()
        with patch.object(gate.previous.evidence, "validate", side_effect=AssertionError("historical 087 proof rejected")):
            with self.assertRaisesRegex(AssertionError, "historical 087 proof rejected"):
                gate.validate(ROOT, row)

    def test_retained_paths_reject_traversal_symlinks_duplicates_and_mutated_bytes(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            records = root / "release-records"
            records.mkdir()
            raw = b'{"syntheticReferenceFixture":true}\n'
            path = records / "mux-089-test.json"
            path.write_bytes(raw)
            ref = {"path": "release-records/mux-089-test.json", "sha256": gate.sha256(raw)}
            self.assertEqual(gate.referenced(root, ref), json.loads(raw))
            for unsafe in ("../mux-089-test.json", "/tmp/mux-089-test.json", "release-records/../mux-089-test.json",
                           "release-records//mux-089-test.json", "release-records/./mux-089-test.json"):
                with self.subTest(path=unsafe), self.assertRaises(AssertionError):
                    gate.referenced(root, {**ref, "path": unsafe})
            target = records / "mux-089-original.json"
            path.rename(target)
            path.symlink_to(target)
            with self.assertRaises(AssertionError):
                gate.referenced(root, ref)
            path.unlink()
            path.write_text("{}\n")
            with self.assertRaisesRegex(AssertionError, "bytes changed"):
                gate.referenced(root, ref)
            duplicate = b'{"same":1,"same":2}'
            path.write_bytes(duplicate)
            with self.assertRaisesRegex(AssertionError, "Duplicate retained JSON key"):
                gate.referenced(root, {**ref, "sha256": gate.sha256(duplicate)})


if __name__ == "__main__":
    unittest.main()
