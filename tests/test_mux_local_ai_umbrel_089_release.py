"""Admit only the reviewed application update and preserve its predecessor."""
import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import mux_local_ai_umbrel_089_release as gate


class SupportReleaseTests(unittest.TestCase):
    def test_absolute_path_import_admits_real_release_in_a_fresh_isolated_process(self):
        code = """
import importlib.util
import pathlib
import sys
root = pathlib.Path(sys.argv[1])
spec = importlib.util.spec_from_file_location('isolated_mux_089_gate', root / 'scripts/mux_local_ai_umbrel_089_release.py')
gate = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gate)
assert gate.validate(root)['version'] == gate.VERSIONS[gate.record(root)[0]['channel']]
"""
        result = subprocess.run([sys.executable, "-I", "-c", code, str(ROOT)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def fixture(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        root = Path(temporary.name)
        shutil.copytree(ROOT / gate.APP, root / gate.APP)
        old, _ = gate.previous.record(ROOT)
        if (ROOT / gate.RECORD_NAME).is_file():
            for name in old["packageFiles"]:
                (root / name).write_bytes(gate.previous_package_bytes(ROOT, name, (ROOT / name).read_bytes()))
        channel = old["channel"]
        image = "ghcr.io/willitmod/5tratmux-app:synthetic-089@sha256:" + "1" * 64
        self.enterContext(patch.dict(gate.IMAGE_REFS, {channel: image}))
        compose_path = root / gate.APP / "docker-compose.yml"
        compose = json.loads(compose_path.read_bytes())
        compose["services"]["server"]["image"] = image
        compose["services"]["server"]["environment"]["APP_VERSION"] = gate.VERSIONS[channel]
        compose_path.write_bytes(gate.canonical_bytes(compose))
        manifest_path = root / gate.APP / "umbrel-app.yml"
        manifest = json.loads(manifest_path.read_bytes())
        old_notes = manifest["releaseNotes"]
        manifest.update(version=gate.VERSIONS[channel], releaseNotes=gate.RELEASE_NOTE + "\n\n" + old_notes)
        manifest_path.write_bytes(gate.canonical_bytes(manifest))
        row = {
            "schemaVersion": 1, "status": "qualified-protected-release", "appId": gate.APP,
            "channel": channel, "version": gate.VERSIONS[channel], "source": gate.SOURCE,
            "imageRef": image, "localAIImageRef": old["localAIImageRef"],
            "localAIPlatforms": old["localAIPlatforms"], "platforms": {},
            "publication": {"path": "release-records/mux-089-synthetic.json", "sha256": "2" * 64},
            "predecessor": {"record": gate.previous.RECORD_NAME,
                "sha256": gate.previous.ADMISSION_LOCKS[channel], "delivery": old["publication"]},
            "releaseNotePrefix": gate.RELEASE_NOTE, "previousReleaseNotes": old_notes,
        }
        return root, self.rehash(root, row), old

    def rehash(self, root, row):
        row = copy.deepcopy(row)
        row["packageFiles"] = {str(path.relative_to(root)): {
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "mode": oct(path.stat().st_mode & 0o777),
        } for path in (root / gate.APP).rglob("*") if path.is_file() or path.is_symlink()}
        return row

    def test_two_runtime_scalars_and_additive_notes_restore_exact_087_bytes(self):
        root, row, old = self.fixture()
        gate.validate_package(root, row, old)
        for name, identity in old["packageFiles"].items():
            with self.subTest(name=name):
                restored = gate._previous_bytes(name, (root / name).read_bytes(), row, old)
                self.assertEqual(gate.sha256(restored), identity["sha256"])

    def test_no_finalized_record_can_be_created_by_editing_claims(self):
        root, row, _ = self.fixture()
        path = root / gate.RECORD_NAME
        path.write_bytes(gate.canonical_bytes(row))
        with patch.dict(gate.ADMISSION_LOCKS, {row["channel"]: None}):
            with self.assertRaisesRegex(AssertionError, "not been finalized"):
                gate.record(root)
        locked = gate.sha256(path.read_bytes())
        for key, value in (("imageRef", "moving:latest"), ("source", {}), ("packageFiles", {})):
            changed = copy.deepcopy(row)
            changed[key] = value
            path.write_bytes(gate.canonical_bytes(changed))
            with self.subTest(key=key), patch.dict(gate.ADMISSION_LOCKS, {row["channel"]: locked}):
                with self.assertRaisesRegex(AssertionError, "Unreviewed"):
                    gate.record(root)

    def test_record_requires_exact_087_record_and_087_artifact_evidence(self):
        root, row, old = self.fixture()
        raw = gate.canonical_bytes(row)
        (root / gate.RECORD_NAME).write_bytes(raw)
        with patch.dict(gate.ADMISSION_LOCKS, {row["channel"]: gate.sha256(raw)}), \
                patch.object(gate.previous, "record", return_value=(old, {})) as historical, \
                patch.object(gate.previous.evidence, "validate") as evidence:
            self.assertEqual(gate.record(root), (row, old))
            historical.assert_called_once_with(root)
            evidence.assert_called_once_with(root, old)
            evidence.side_effect = AssertionError("historical artifact proof rejected")
            with self.assertRaisesRegex(AssertionError, "historical artifact proof rejected"):
                gate.record(root)

    def test_dispatcher_selects_089_before_retained_087(self):
        import mux_umbrel_release as dispatcher
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            for name in (gate.RECORD_NAME, gate.previous.RECORD_NAME):
                (root / name).write_text("{}\n")
            result = {"version": "synthetic-089-dispatch"}
            with patch.object(gate, "validate", return_value=result) as current, \
                    patch.object(gate.previous, "validate", side_effect=AssertionError("wrong predecessor")):
                self.assertEqual(dispatcher.validate(root), result)
                current.assert_called_once_with(root)
                with self.assertRaises(AssertionError):
                    dispatcher.validate(root, check_baseline=True)

    def test_rehashed_runtime_cannot_replace_companion_or_expand_security(self):
        root, row, old = self.fixture()
        path = root / gate.APP / "docker-compose.yml"
        original = json.loads(path.read_bytes())
        mutations = {
            "companion": lambda x: x["services"]["local_ai"].update(image="unreviewed:latest"),
            "companion-memory": lambda x: x["services"]["local_ai"].update(mem_limit="8g"),
            "socket": lambda x: x["services"]["server"]["volumes"].append("/var/run/docker.sock:/var/run/docker.sock"),
            "port": lambda x: x["services"]["server"].update(ports=["21222:21222"]),
            "privileged": lambda x: x["services"]["server"].update(privileged=True),
            "user": lambda x: x["services"]["server"].update(user="0:0"),
            "password": lambda x: x["services"]["server"]["environment"].update(MUX_OPERATOR_PASSWORD="shared"),
            "app-version": lambda x: x["services"]["server"]["environment"].update(APP_VERSION="0.9.90"),
            "extra-service": lambda x: x["services"].update(extra={"image": "unreviewed:latest"}),
        }
        for label, mutate in mutations.items():
            model = copy.deepcopy(original)
            mutate(model)
            path.write_bytes(gate.canonical_bytes(model))
            with self.subTest(change=label), self.assertRaises(AssertionError):
                gate.validate_package(root, self.rehash(root, row), old)

    def test_rehashed_manifest_cannot_drop_old_notes_or_change_other_fields(self):
        root, row, old = self.fixture()
        path = root / gate.APP / "umbrel-app.yml"
        original = json.loads(path.read_bytes())
        changes = {"releaseNotes": gate.RELEASE_NOTE, "port": 7331,
            "deterministicPassword": False, "permissions": ["docker"],
            "storage": {"dataRoot": "/"}, "description": "Unreviewed description"}
        for key, value in changes.items():
            model = copy.deepcopy(original)
            model[key] = value
            path.write_bytes(gate.canonical_bytes(model))
            with self.subTest(field=key), self.assertRaises(AssertionError):
                gate.validate_package(root, self.rehash(root, row), old)

    def test_inventory_modes_and_unchanged_files_remain_exact_after_rehash(self):
        root, row, old = self.fixture()
        for name in ("hooks/pre-start", "icon.png", "data/.gitkeep"):
            path = root / gate.APP / name
            before = path.read_bytes()
            path.write_bytes(before + b"unreviewed")
            try:
                with self.subTest(file=name), self.assertRaises(AssertionError):
                    gate.validate_package(root, self.rehash(root, row), old)
            finally:
                path.write_bytes(before)
        hook = root / gate.APP / "hooks/pre-start"
        hook.chmod(0o644)
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash(root, row), old)
        hook.chmod(0o755)
        extra = root / gate.APP / "extra.json"
        extra.write_text("{}")
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash(root, row), old)
        extra.unlink()
        directory = root / gate.APP / "unexpected-empty-directory"
        directory.mkdir()
        with self.assertRaisesRegex(AssertionError, "Unexpected package directory"):
            gate.validate_package(root, self.rehash(root, row), old)
        directory.rmdir()
        icon = root / gate.APP / "icon.png"
        destination = root / "outside.png"
        icon.rename(destination)
        icon.symlink_to(destination)
        with self.assertRaises(AssertionError):
            gate.validate_package(root, self.rehash(root, row), old)

    @unittest.skipUnless((ROOT / gate.RECORD_NAME).is_file(), "Verified publication not finalized during preparation")
    def test_actual_current_protected_publication_and_rollback(self):
        row = gate.validate(ROOT)
        self.assertEqual(row["version"], gate.VERSIONS[row["channel"]])
        _, old = gate.record(ROOT)
        for name, identity in old["packageFiles"].items():
            self.assertEqual(gate.sha256(gate.previous_package_bytes(ROOT, name, (ROOT / name).read_bytes())),
                             identity["sha256"])


if __name__ == "__main__":
    unittest.main()
