"""Exact 0.9.87 admission; historical qualification stays bound to its images."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mux_local_ai_umbrel_compiled_release as previous
import mux_local_ai_umbrel_successor_release as gate


def serialized(model):
    return (json.dumps(model, indent=2) + "\n").encode()


class PublishedSuccessorTests(unittest.TestCase):
    def retained_087_bytes(self, name, raw):
        # A new application release must not turn old qualification into a
        # claim about today's package. Restore only its independently admitted
        # exact predecessor bytes before exercising the unchanged 0.9.87 gate.
        if (ROOT / "MUX-UMBREL-0.9.89-2026-11-30.json").is_file():
            import mux_local_ai_umbrel_089_release as successor
            return successor.previous_package_bytes(ROOT, name, raw)
        return raw

    def package_fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        shutil.copytree(ROOT / gate.APP, root / gate.APP)
        row, old = gate.record(ROOT)
        for name in row["packageFiles"]:
            (root / name).write_bytes(self.retained_087_bytes(name, (ROOT / name).read_bytes()))
        return root, copy.deepcopy(row), old

    def rehash_package(self, root, row):
        row = copy.deepcopy(row)
        row["packageFiles"] = {
            str(path.relative_to(root)): {
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                "mode": oct(path.stat().st_mode & 0o777),
            }
            for path in (root / gate.APP).rglob("*")
            if path.is_file() or path.is_symlink()
        }
        return row

    def test_actual_current_publication_and_package_are_admitted(self):
        root, row, old = self.package_fixture()
        self.assertEqual(row["version"], gate.VERSIONS[row["channel"]])
        self.assertEqual(row["imageRef"], gate.IMAGE_REFS[row["channel"]])
        self.assertEqual(row["localAIImageRef"], gate.LOCAL_AI_IMAGE)
        self.assertEqual(old["version"], previous.VERSIONS[row["channel"]])
        gate.validate_package(root, row, old)
        # The complete retained gate still reads its real immutable receipts.
        for path in ROOT.glob("MUX-UMBREL-*.json"):
            shutil.copy2(path, root / path.name)
        shutil.copytree(ROOT / "release-records", root / "release-records")
        self.assertEqual(gate.validate(root), row)

    def test_exact_package_rollback_matches_every_locked_predecessor_file(self):
        row, old = gate.record(ROOT)
        self.assertEqual(set(row["packageFiles"]), set(old["packageFiles"]))
        for name, identity in old["packageFiles"].items():
            with self.subTest(name=name):
                current = self.retained_087_bytes(name, (ROOT / name).read_bytes())
                restored = gate.previous_package_bytes(ROOT, name, current)
                self.assertEqual(hashlib.sha256(restored).hexdigest(), identity["sha256"])
                if name.endswith(("hooks/pre-start", "icon.png", "data/.gitkeep")):
                    self.assertEqual(restored, current)

    def test_current_record_takes_priority_over_retained_085_record(self):
        import mux_umbrel_release as dispatcher

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / gate.RECORD_NAME).write_text("{}\n")
            (root / previous.RECORD_NAME).write_text("{}\n")
            result = {"version": "0.9.87", "syntheticDispatchFixture": True}
            with patch.object(gate, "validate", return_value=result) as current, \
                    patch.object(previous, "validate", side_effect=AssertionError("old dispatcher selected")):
                self.assertEqual(dispatcher.validate(root), result)
                current.assert_called_once_with(root)
                with self.assertRaises(AssertionError):
                    dispatcher.validate(root, check_baseline=True)

    def test_unfinalized_record_cannot_authorize_itself(self):
        channel = json.loads((ROOT / gate.RECORD_NAME).read_bytes())["channel"]
        with patch.dict(gate.ADMISSION_LOCKS, {channel: None}):
            with self.assertRaises(AssertionError):
                gate.record(ROOT)

    def test_editable_current_record_cannot_authorize_other_identities_or_hashes(self):
        original = json.loads((ROOT / gate.RECORD_NAME).read_bytes())
        changes = {
            "version": "0.9.88",
            "imageRef": "moving:latest",
            "localAIImageRef": "unreviewed-companion:latest",
            "source": {"sourceRevision": "0" * 40, "sourceTree": "0" * 40},
            "packageFiles": {},
            "publication": {"path": "release-records/unreviewed.json", "sha256": "0" * 64},
        }
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for key, value in changes.items():
                changed = copy.deepcopy(original)
                changed[key] = value
                (root / gate.RECORD_NAME).write_bytes(serialized(changed))
                with self.subTest(field=key), self.assertRaises(AssertionError):
                    gate.record(root)

    def test_current_admission_requires_both_historical_record_and_delivery_validation(self):
        historical, older = previous.record(ROOT)
        previous.validate_delivery(ROOT, historical, older)
        _, admitted = gate.record(ROOT)
        self.assertEqual(admitted, historical)
        with patch.object(previous, "record", side_effect=AssertionError("historical record rejected")):
            with self.assertRaisesRegex(AssertionError, "historical record rejected"):
                gate.record(ROOT)
        with patch.object(previous, "validate_delivery", side_effect=AssertionError("historical delivery rejected")):
            with self.assertRaisesRegex(AssertionError, "historical delivery rejected"):
                gate.record(ROOT)

    def test_rehashed_package_cannot_expand_runtime_or_change_security(self):
        root, row, old = self.package_fixture()
        path = root / gate.APP / "docker-compose.yml"
        original = json.loads(path.read_bytes())
        changes = {
            "privileged": lambda x: x["services"]["server"].update(privileged=True),
            "root-user": lambda x: x["services"]["server"].update(user="0:0"),
            "writable-root": lambda x: x["services"]["server"].update(read_only=False),
            "docker-socket": lambda x: x["services"]["server"]["volumes"].append("/var/run/docker.sock:/var/run/docker.sock"),
            "published-port": lambda x: x["services"]["server"].update(ports=["21222:21222", "7331:7331"]),
            "literal-password": lambda x: x["services"]["server"]["environment"].update(MUX_OPERATOR_PASSWORD="fixed-password"),
            "wrong-channel": lambda x: x["services"]["server"]["environment"].update(APP_CHANNEL="unreviewed"),
            "wrong-version": lambda x: x["services"]["server"]["environment"].update(APP_VERSION="0.9.88"),
            "wrong-app": lambda x: x["services"]["server"].update(image="unreviewed:latest"),
            "wrong-companion": lambda x: x["services"]["local_ai"].update(image="unreviewed:latest"),
            "companion-memory": lambda x: x["services"]["local_ai"].update(mem_limit="8g"),
            "companion-socket-mount": lambda x: x["services"]["local_ai"]["volumes"].append("/tmp/other:/extra"),
            "extra-service": lambda x: x["services"].update(unreviewed={"image": "unreviewed:latest"}),
        }
        for label, mutate in changes.items():
            changed = copy.deepcopy(original)
            mutate(changed)
            path.write_bytes(serialized(changed))
            with self.subTest(change=label), self.assertRaises(AssertionError):
                gate.validate_package(root, self.rehash_package(root, row), old)

    def test_rehashed_package_cannot_change_other_manifest_fields(self):
        root, row, old = self.package_fixture()
        path = root / gate.APP / "umbrel-app.yml"
        original = json.loads(path.read_bytes())
        changes = {
            "version": "0.9.88",
            "port": 7331,
            "deterministicPassword": False,
            "permissions": ["docker"],
            "dependencies": ["unreviewed-app"],
            "icon": "https://example.invalid/unreviewed.png",
            "storage": {"dataRoot": "/"},
            "description": "Unreviewed replacement description",
        }
        for key, value in changes.items():
            changed = copy.deepcopy(original)
            changed[key] = value
            path.write_bytes(serialized(changed))
            with self.subTest(field=key), self.assertRaises(AssertionError):
                gate.validate_package(root, self.rehash_package(root, row), old)

    def test_rehashed_inventory_still_rejects_missing_and_added_files(self):
        root, row, old = self.package_fixture()
        path = root / gate.APP / "unreviewed.yml"
        path.write_text("services: {}\n")
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash_package(root, row), old)
        path.unlink()
        (root / gate.APP / "data/.gitkeep").unlink()
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash_package(root, row), old)

    def test_rehashed_package_cannot_replace_unchanged_hook_artwork_or_placeholder(self):
        root, row, old = self.package_fixture()
        for name in ("hooks/pre-start", "icon.png", "data/.gitkeep"):
            path = root / gate.APP / name
            original = path.read_bytes()
            path.write_bytes(original + b"\n# unreviewed\n")
            try:
                with self.subTest(name=name), self.assertRaises(AssertionError):
                    gate.validate_package(root, self.rehash_package(root, row), old)
            finally:
                path.write_bytes(original)

    def test_rehashed_modes_and_symlinks_cannot_replace_regular_package_files(self):
        root, row, old = self.package_fixture()
        for name, mode in (("hooks/pre-start", 0o644), ("umbrel-app.yml", 0o755)):
            path = root / gate.APP / name
            original_mode = path.stat().st_mode & 0o777
            path.chmod(mode)
            try:
                with self.subTest(name=name), self.assertRaises(AssertionError):
                    gate.validate_package(root, self.rehash_package(root, row), old)
            finally:
                path.chmod(original_mode)
        path = root / gate.APP / "icon.png"
        target = root / "outside-icon.png"
        path.rename(target)
        path.symlink_to(target)
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash_package(root, row), old)


if __name__ == "__main__":
    unittest.main()
