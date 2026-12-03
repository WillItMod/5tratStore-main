"""Exact BCH2 v27.0.4 node successor; reverse it before frozen older contracts."""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import stat
import subprocess

import yaml

ROOT = Path(__file__).resolve().parents[1]
APP = 'willitmod-dev-axebch2'
RECORD = 'BCH2-NODE-2026-12-03.json'
TAG = '27.0.4-20261203'
UPSTREAM_REVISION = '1658361206875c653d8ebba1277685cae6c4b0f9'
SOURCE_ARCHIVE_SHA256 = '67e1529b3bcf6a11567c0247980c90bcecbf238e55e0a651313a763e720402ea'
BASELINES = {'MAIN': 'a0d532260ff2afabcc599ac2f3c49811a4e21bba', 'DEV': 'e73db25c611d0416cda698c8bbe36ee9fd9a86dd'}
VERSIONS = {'MAIN': '0.2.4', 'DEV': '0.2.4-dev'}
PREVIOUS_VERSIONS = {'MAIN': '0.2.3', 'DEV': '0.2.3-dev'}
RECORD_SHA256 = {'MAIN': '8d9b60b21f41199909e1aa488c7b642571505a80fe22cde411d717dc129ecf29', 'DEV': '582f7cee340a7fa1bb4e3368364ca7ab881f2c955414c0e45f77d6067a430a0e'}
OLD_IMAGE = 'ghcr.io/willitmod/axebch2-node:0.1.34-fresh-entrypoint-dev-20261014@sha256:f90cbc4bc844a773b864c6f33300289a362b6ccd48aa014fd738578a608ca697'
NOTE = 'Mandatory Bitcoin Cash II node update built from the official v27.0.4 tag. Install before block 92,736 (expected December 4, 2026 around 08:30 UTC). Pre-fork, unpruned mainnet nodes rebuild chainstate automatically. Late, pruned, testnet, stalled, or v27.0.3 nodes past block 91,800 need full -reindex; chainstate-only reindex is insufficient. Use CashAddr or legacy payout addresses. For custom addresstype/changetype or regtest configurations, follow the [upstream v27.0.4 instructions](https://github.com/BitcoincashII/bitcoincashII-core/releases/tag/v27.0.4). App and pool images, stored data, settings, ports, retention protection, and migration keys are preserved; this update requests no new automatic resync or reindex.'
MANIFESTS = ('umbrel-app.yml', 'global-app.yml')
SHA = re.compile(r'sha256:[0-9a-f]{64}\Z')


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def git(root, *args):
    return subprocess.check_output(['git', *args], cwd=root)


def channel(root=ROOT):
    value = json.loads((root / 'BCH-HEALTH-RELEASE-2026-10-16.json').read_text())['channel']
    assert value in VERSIONS
    return value


def record(root=ROOT):
    release_channel = channel(root)
    raw = (root / RECORD).read_bytes()
    assert sha(raw) == RECORD_SHA256[release_channel], 'Unreviewed BCH2 node release record'
    row = json.loads(raw)
    assert (row['schemaVersion'], row['status']) == (1, 'qualified-node-only')
    assert (row['appId'], row['channel'], row['version'], row['previousVersion'], row['baselineCommit']) == (
        APP, release_channel, VERSIONS[release_channel], PREVIOUS_VERSIONS[release_channel], BASELINES[release_channel])
    assert row['previousNodeImageRef'] == OLD_IMAGE and row['note'] == NOTE
    assert row['upstreamRepository'] == 'https://github.com/BitcoincashII/bitcoincashII-core'
    assert row['upstreamTag'] == 'v27.0.4'
    assert row['upstreamRevision'] == UPSTREAM_REVISION
    assert row['sourceArchiveSHA256'] == SOURCE_ARCHIVE_SHA256
    digest = row['nodeImageRef'].split('@')[-1]
    assert SHA.fullmatch(digest) and digest != 'sha256:' + '0' * 64
    assert row['nodeImageRef'] == 'ghcr.io/willitmod/axebch2-node:' + TAG + '@' + digest
    assert row['applicationImageChanged'] is False and row['poolImageChanged'] is False
    assert row['retentionPolicyChanged'] is False and row['migrationKeysChanged'] is False
    validate_publication(row, root)
    return row


def validate_publication(row, root=ROOT):
    path = row['publication']['path']
    assert path == 'release-records/bch2-27.0.4-publication.json'
    raw = (root / path).read_bytes()
    assert sha(raw) == row['publication']['sha256'], 'BCH2 node publication proof changed'
    proof = json.loads(raw)
    assert proof['status'] == 'published'
    assert proof['imageRef'] == row['nodeImageRef']
    assert proof['indexDigest'] == row['nodeImageRef'].split('@')[-1]
    assert proof['upstreamRevision'] == UPSTREAM_REVISION
    assert proof['sourceArchiveSHA256'] == SOURCE_ARCHIVE_SHA256
    assert re.fullmatch(r'[0-9a-f]{40}', proof['sourceRevision']) and proof['sourceRevision'] != '0' * 40
    assert re.fullmatch(r'[0-9a-f]{40}', proof['sourceTree']) and proof['sourceTree'] != '0' * 40
    assert re.fullmatch(r'https://github.com/WillItMod/AxeBCH2_Build/actions/runs/[0-9]+', proof['workflowURL'])
    assert proof['anonymousIndexAndBothPlatformsVerified'] is True
    assert set(proof['platforms']) == {'amd64', 'arm64'}
    for architecture, platform in proof['platforms'].items():
        assert SHA.fullmatch(platform['manifestDigest']) and SHA.fullmatch(platform['configDigest'])
        runtime = platform['runtimeProof']
        assert runtime['ok'] is True and runtime['architecture'] == architecture
        assert runtime['image'] == 'ghcr.io/willitmod/axebch2-node@' + platform['manifestDigest']
        assert runtime['platform_config_digest'] == platform['configDigest']
        assert runtime['upstream_revision'] == UPSTREAM_REVISION and runtime['upstream_tag'] == 'v27.0.4'
        labels = runtime['labels']
        assert labels['org.opencontainers.image.revision'] == proof['sourceRevision']
        assert labels['io.willitmod.bch2.upstream-revision'] == UPSTREAM_REVISION
        assert labels['io.willitmod.bch2.source-archive-sha256'] == SOURCE_ARCHIVE_SHA256
        assert labels['io.willitmod.bch2.runtime-base'] == OLD_IMAGE.split('@')[-1]
        assert runtime['rpc_version'] == 270004
        assert runtime['mined_height'] == runtime['restarted_height'] == 302
        assert re.fullmatch(r'[0-9a-f]{64}', runtime['retained_bestblockhash'])
        assert runtime['clean_shutdown_exit_codes'] == [0, 0]
        assert runtime['entrypoint_matches_reviewed_source'] is True
        assert runtime['network_mode'] == 'none' and runtime['host_data_mounted'] is False
        assert runtime['rules_height_crossed'] == 250 and runtime['upgrade10_height_crossed'] == 301
    return proof


def baseline_bytes(root, name):
    return git(root, 'show', BASELINES[channel(root)] + ':' + name)


def expected_bytes(root, name):
    before = baseline_bytes(root, name)
    row = record(root)
    if name == APP + '/docker-compose.yml':
        assert before.count(OLD_IMAGE.encode()) == 2
        after = before.replace(OLD_IMAGE.encode(), row['nodeImageRef'].encode())
        old = ('APP_VERSION: "' + row['previousVersion'] + '"').encode()
        assert after.count(old) == 1
        return after.replace(old, ('APP_VERSION: "' + row['version'] + '"').encode(), 1)
    if name in {APP + '/' + filename for filename in MANIFESTS}:
        old = ('version: "' + row['previousVersion'] + '"').encode()
        assert before.count(old) == 1 and before.count(b'releaseNotes: >-\n') == 1
        return before.replace(old, ('version: "' + row['version'] + '"').encode(), 1).replace(
            b'releaseNotes: >-\n', ('releaseNotes: >-\n  ' + NOTE + '\n\n').encode(), 1)
    return before


def previous_bytes(root, name, raw):
    if not name.startswith(APP + '/'):
        return raw
    if raw == expected_bytes(root, name):
        return baseline_bytes(root, name)
    return raw


def previous_model(current, root=ROOT):
    row = record(root)
    if current.get('services', {}).get('app', {}).get('environment', {}).get('APP_VERSION') != row['version']:
        return copy.deepcopy(current)
    assert current == yaml.safe_load(expected_bytes(root, APP + '/docker-compose.yml')), 'Unreviewed BCH2 node runtime delta'
    return yaml.safe_load(baseline_bytes(root, APP + '/docker-compose.yml'))


def previous_manifest(current, filename, root=ROOT):
    row = record(root)
    if current.get('version') != row['version']:
        return copy.deepcopy(current)
    assert current == yaml.safe_load(expected_bytes(root, APP + '/' + filename)), 'Unreviewed BCH2 node manifest delta'
    return yaml.safe_load(baseline_bytes(root, APP + '/' + filename))


def package_version(app_id, historical, root=ROOT):
    if app_id != APP:
        return historical
    row = record(root)
    assert historical in (row['previousVersion'], row['version']), 'Unreviewed BCH2 node predecessor version'
    return row['version']


def validate(root=ROOT):
    row = record(root)
    names = git(root, 'ls-tree', '-r', '--name-only', row['baselineCommit'], '--', APP).decode().splitlines()
    paths = {str(path.relative_to(root)): path for path in (root / APP).rglob('*') if path.is_file() or path.is_symlink()}
    assert set(paths) == set(names) == set(row['packageFiles']), 'BCH2 node package inventory changed'
    for name, path in paths.items():
        assert stat.S_ISREG(path.lstat().st_mode), 'BCH2 node package symlink forbidden'
        mode = git(root, 'ls-tree', row['baselineCommit'], '--', name).decode().split()[0]
        assert ('100755' if path.stat().st_mode & 0o111 else '100644') == mode, 'BCH2 node package mode changed'
        assert path.read_bytes() == expected_bytes(root, name), 'Unreviewed BCH2 node package bytes: ' + name
        assert sha(path.read_bytes()) == row['packageFiles'][name]['sha256']
        assert oct(stat.S_IMODE(path.stat().st_mode)) == row['packageFiles'][name]['mode']
    current = yaml.safe_load((root / APP / 'docker-compose.yml').read_text())
    before = previous_model(current, root)
    assert current['services']['bch2']['image'] == current['services']['app']['environment']['BCH2_NODE_IMAGE'] == row['nodeImageRef']
    assert current['services']['app']['image'] == before['services']['app']['image']
    assert current['services']['ckpool'] == before['services']['ckpool']
    assert current['x-5tratumos-stop-policy'] == before['x-5tratumos-stop-policy']
    assert current['services']['bch2']['environment'] == before['services']['bch2']['environment']
    return row


if __name__ == '__main__':
    argparse.ArgumentParser(description=__doc__).parse_args()
    row = validate()
    print(json.dumps({'result': 'PASS', 'channel': row['channel'], 'version': row['version'], 'nodeImageRef': row['nodeImageRef']}))
