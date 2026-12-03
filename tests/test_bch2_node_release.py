"""The node successor must preserve every unrelated recipe and retention field."""
import copy
import importlib.util
import json
from pathlib import Path
import shutil
import tempfile
import unittest

import yaml

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location('bch2_node_release_tests', ROOT / 'scripts/bch2_node_release.py')
release = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(release)


class BCH2NodeReleaseTests(unittest.TestCase):
    def test_exact_current_package_and_complete_predecessor_are_verified(self):
        row = release.validate(ROOT)
        current = yaml.safe_load((ROOT / release.APP / 'docker-compose.yml').read_text())
        before = release.previous_model(current, ROOT)
        self.assertEqual(current['services']['bch2']['image'], row['nodeImageRef'])
        self.assertEqual(before, yaml.safe_load(release.baseline_bytes(ROOT, release.APP + '/docker-compose.yml')))
        for filename in release.MANIFESTS:
            current_manifest = yaml.safe_load((ROOT / release.APP / filename).read_text())
            self.assertEqual(release.previous_manifest(current_manifest, filename, ROOT),
                             yaml.safe_load(release.baseline_bytes(ROOT, release.APP + '/' + filename)))
        self.assertEqual(release.package_version(release.APP, row['previousVersion'], ROOT), row['version'])

    def test_images_mounts_ports_retention_migration_and_payout_changes_are_rejected(self):
        current = yaml.safe_load((ROOT / release.APP / 'docker-compose.yml').read_text())
        mutations = [
            (['services', 'app', 'image'], 'moving:latest'),
            (['services', 'app', 'volumes'], []),
            (['services', 'app', 'environment', 'BCH2_NODE_IMAGE'], 'unreviewed:node'),
            (['services', 'bch2', 'image'], 'unreviewed:node'),
            (['services', 'bch2', 'ports'], ['123:8339']),
            (['services', 'bch2', 'environment', 'ONE_TIME_FULL_RESYNC_KEY'], 'new-destructive-migration'),
            (['services', 'bch2', 'environment', 'ONE_TIME_REINDEX_KEY'], 'new-reindex'),
            (['services', 'ckpool', 'image'], 'unreviewed:pool'),
            (['services', 'ckpool', 'environment', 'PAYOUT_ADDRESS'], 'unreviewed-payout'),
            (['services', 'init_permissions', 'command'], []),
            (['x-5tratumos-stop-policy', 'requiresRetention', 'appSourceRevision'], '0' * 40),
        ]
        for path, value in mutations:
            changed = copy.deepcopy(current)
            node = changed
            for key in path[:-1]:
                node = node[key]
            node[path[-1]] = value
            with self.subTest(path=path), self.assertRaises(AssertionError):
                release.previous_model(changed, ROOT)

    def test_unrelated_manifest_edits_are_rejected(self):
        for filename in release.MANIFESTS:
            current = yaml.safe_load((ROOT / release.APP / filename).read_text())
            for key, value in [('releaseNotes', 'replacement'), ('port', 9999), ('dependencies', ['unreviewed'])]:
                changed = copy.deepcopy(current)
                changed[key] = value
                with self.subTest(filename=filename, key=key), self.assertRaises(AssertionError):
                    release.previous_manifest(changed, filename, ROOT)

    def test_editable_record_cannot_authorize_another_node_or_version(self):
        with tempfile.TemporaryDirectory(prefix='bch2-node-record-') as temp:
            root = Path(temp)
            shutil.copyfile(ROOT / 'BCH-HEALTH-RELEASE-2026-10-16.json', root / 'BCH-HEALTH-RELEASE-2026-10-16.json')
            row = json.loads((ROOT / release.RECORD).read_text())
            for key, value in [('version', '99.0.0'), ('nodeImageRef', 'unreviewed:node'), ('migrationKeysChanged', True)]:
                changed = copy.deepcopy(row)
                changed[key] = value
                (root / release.RECORD).write_text(json.dumps(changed))
                with self.subTest(key=key), self.assertRaises(AssertionError):
                    release.record(root)


    def test_publication_requires_matching_images_source_and_actual_native_runtime(self):
        row = release.record(ROOT)
        proof = json.loads((ROOT / row['publication']['path']).read_text())
        mutations = [
            (['indexDigest'], 'sha256:' + '0' * 64),
            (['upstreamRevision'], '0' * 40),
            (['sourceArchiveSHA256'], '0' * 64),
            (['anonymousIndexAndBothPlatformsVerified'], False),
            (['platforms', 'arm64', 'configDigest'], 'sha256:' + '0' * 64),
            (['platforms', 'amd64', 'runtimeProof', 'rpc_version'], 270002),
            (['platforms', 'arm64', 'runtimeProof', 'restarted_height'], 0),
        ]
        with tempfile.TemporaryDirectory(prefix='bch2-node-proof-') as temp:
            root = Path(temp)
            path = root / row['publication']['path']
            path.parent.mkdir(parents=True)
            for keys, value in mutations:
                changed = copy.deepcopy(proof)
                node = changed
                for key in keys[:-1]:
                    node = node[key]
                node[keys[-1]] = value
                path.write_text(json.dumps(changed))
                edited_row = copy.deepcopy(row)
                edited_row['publication']['sha256'] = release.sha(path.read_bytes())
                with self.subTest(keys=keys), self.assertRaises(AssertionError):
                    release.validate_publication(edited_row, root)


if __name__ == '__main__':
    unittest.main()
