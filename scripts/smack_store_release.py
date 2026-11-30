"""Exact Smack 0.11.23 admission before the frozen historical release chain."""
import copy
import hashlib
import json
from pathlib import Path
import stat

ROOT = Path(__file__).resolve().parents[1]
APP = "willitmod-dev-5tratsmack"
SOURCE = "42ef8e00bbdfe67dbade44ef6c56aa0f2676c986"
IMAGE = "ghcr.io/willitmod/5tratsmack-app:0.11.23-store.42ef8e00bbdf@sha256:598071c0e8a0e01e837b1b8c375c71390d75e2180673ea5dff1af1b613f50404"
OLD_IMAGE = "ghcr.io/willitmod/5tratsmack-app:0.11.22-hero.6fc6597c3aba@sha256:304566aaf4374398d10e53612f1b1ccce89344e6fcf4a51293006d9c8f2111e9"
PLATFORM = "${APP_5TRATSMACK_PLATFORM:-5TRATUMOS}"
EXPORT = b'#!/usr/bin/env bash\n# Umbrel sources this hook before Compose; native 5tratumOS uses the default.\nexport APP_5TRATSMACK_PLATFORM="UMBREL"\n'
LOCKS = {
    "DEV": "1da548e25ead150e98ed5adb30e169be886de9155f408dcf24e834d0baff59c6",
    "MAIN": "8ad3b52b42692289c68310662633a9742e489346243eaefcc05365c2c0252b04",
}


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def digest(model):
    return sha256(json.dumps(model, sort_keys=True, separators=(",", ":")).encode())


def record(root=ROOT):
    raw = (root / "SMACK-STORE-UPDATE-2026-10-15.json").read_bytes()
    result = json.loads(raw)
    assert result["schemaVersion"] == 1 and result["appId"] == APP
    assert sha256(raw) == LOCKS[result["channel"]], "Unreviewed Smack release record"
    assert result["imageRef"] == IMAGE and result["sourceRevision"] == SOURCE
    assert result["compiledCoreVersion"] == "0.11.23"
    return result


def package_version(app_id, historical):
    if app_id != APP:
        return historical
    r = record()
    assert historical in (r["previousVersion"], r["version"])
    return r["version"]


def previous_store_model(app_id, current):
    restored = copy.deepcopy(current)
    if app_id != APP:
        return restored
    r = record()
    c = r["runtimeContract"]
    if digest(current) == c["beforeModelSHA256"]:
        return restored
    assert digest(current) == c["afterModelSHA256"], "Unreviewed complete Smack model"
    expected = {
        ("services", "app", "image"): (OLD_IMAGE, IMAGE),
        ("services", "app", "environment", "APP_IMAGE"): (OLD_IMAGE, IMAGE),
        ("services", "app", "environment", "APP_VERSION"): ("0.11.21", r["version"]),
        ("services", "app", "environment", "FIVETRAT_RELEASE_TAG"): ("0.11.21", r["version"]),
        ("services", "app", "environment", "APP_REVISION"): ("f41e154a74afbd54f67545d0b95d18506a336fa1", SOURCE),
        ("services", "app", "environment", "APP_PLATFORM"): ("5TRATUMOS", PLATFORM),
    }
    assert len(c["changes"]) == len(expected)
    assert {tuple(row["path"]) for row in c["changes"]} == set(expected)
    for row in c["changes"]:
        path = tuple(row["path"])
        before, after = expected[path]
        assert (row["before"], row["after"]) == (before, after)
        node = restored
        for key in path[:-1]:
            node = node[key]
        assert node[path[-1]] == after
        node[path[-1]] = before
    assert digest(restored) == c["beforeModelSHA256"]
    return restored


def validate_files(root=ROOT):
    r = record(root)
    expected = r["packageFiles"]
    current = {str(p.relative_to(root)) for p in (root / APP).rglob("*") if p.is_file() or p.is_symlink()}
    assert current == set(expected), "Unexpected Smack package file inventory"
    for name, identity in expected.items():
        path = root / name
        s = path.lstat()
        assert stat.S_ISREG(s.st_mode), "Smack package file must be regular"
        assert sha256(previous_worker_bytes(root, name, path.read_bytes())) == identity["sha256"], "Smack package bytes differ: " + name
        assert oct(stat.S_IMODE(s.st_mode)) == identity["mode"], "Smack package mode differs: " + name
    assert (root / APP / "exports.sh").read_bytes() == EXPORT
    assert stat.S_IMODE((root / APP / "exports.sh").stat().st_mode) == 0o755
    for name, identity in r["frozenRecords"].items():
        assert sha256((root / name).read_bytes()) == identity, "Historical record changed: " + name
    p = r["publication"]
    raw = (root / p["path"]).read_bytes()
    assert sha256(raw) == p["sha256"] == "aa342c83324aea9e3d453170371a97a4371eb16e8dc5c8928b38909a51fe3664"
    publication = json.loads(raw)
    assert publication["source"] == SOURCE and publication["version"] == "0.11.23"
    assert publication["index"] == IMAGE.split("@", 1)[1]
    assert publication["run"] == p["workflowRun"] == 38750784963
    assert publication["anonymousTagAndImmutableIndexMatch"] is True
    assert publication["nativeHTTPHtmlAboutVersion"] == "0.11.23"
    assert publication["portsChanged"] is False
    assert set(publication["platforms"]) == {"amd64", "arm64"}
    assert all(row["nativeConfigExact"] and row["onlyOneAddedLayer"] for row in publication["platforms"].values())
    assert publication["all13ApplicationFilesAccountedForAnd11Unchanged"] is True
    platform = r["platformDelivery"]
    raw = (root / platform["path"]).read_bytes()
    assert sha256(raw) == platform["sha256"] == "a5068beb1ca459443237d5c83f44e7506d63ebcac79e8ea6779fa7e001de643d"
    proof = json.loads(raw)
    assert proof["schemaVersion"] == 1 and proof["result"] == "PASS"
    assert proof["appImageRef"] == IMAGE
    binding = proof["packageBinding"][r["channel"].lower()]
    assert binding["currentComposeSHA256"] == expected[APP + "/docker-compose.yml"]["sha256"]
    assert binding["exportsSHA256"] == sha256(EXPORT) and binding["exportsMode"] == "0755"
    assert binding["wholeParsedModelIdenticalToTested"] is True
    assert proof["runtimeDelta"]["expression"] == PLATFORM
    assert proof["runtimeDelta"]["allOtherRuntimeFieldsRetained"] is True
    assert proof["compose"]["bothChannelsPassed"] and proof["compose"]["wholeParsedModelsOnlyPlatformChanged"]
    assert {row["version"] for row in proof["umbrel"]} == {"1.7.4", "2.0.0"}
    assert all(row["sourceAppBeforeCompose"] for row in proof["umbrel"])
    tests = proof["catalogueTests"]
    assert sha256((root / tests["file"]).read_bytes()) == tests["sha256"]
    return r


# Exact 0.11.24 app-only successor, reversed before the immutable 0.11.23 proof.
WORKER_RECORD = "SMACK-WORKER-FLEET-2026-11-30.json"
WORKER_RECORD_SHA256 = "9c299d88abbd59861b91a1344e2ff495a659686264151ef64ab4dbff3982d1af"
WORKER_SOURCE = "760a2c89f6b5e96fef36fc4cb8e19c2ebcbccd38"
WORKER_IMAGE = "ghcr.io/willitmod/5tratsmack-app:0.11.24@sha256:683bdfe30ca109427f6f2d3d302fb23792118faf94aa6f021ba7e284eccd498d"
WORKER_NOTE = 'Keeps named Smack workers active from recent accepted shares, including when Orbit telemetry is unavailable. Worker names remain visible without inventing hardware telemetry. Existing node, pool and trading images, wallets, mining settings, ports and stored data are retained.'


def validate_worker_publication(root, row):
    index = WORKER_IMAGE.split("@", 1)[1]
    if "publication" not in row:
        assert index == "sha256:" + "0" * 64, "Final Smack release requires publication evidence"
        return
    publication = row["publication"]
    assert publication["path"] == "release-records/smack-0.11.24-protected-image.json"
    raw = (root / publication["path"]).read_bytes()
    assert sha256(raw) == publication["sha256"], "Smack worker publication evidence changed"
    proof = json.loads(raw)
    assert proof["schemaVersion"] == 1 and proof["version"] == "0.11.24"
    assert proof["sourceRevision"] == WORKER_SOURCE and proof["indexDigest"] == index
    assert set(proof["platforms"]) == {"amd64", "arm64"}
    for platform in proof["platforms"].values():
        assert platform["layerInspectionPassed"] is True and platform["runtimeSmoke"] is True


def worker_record(root=ROOT):
    raw = (root / WORKER_RECORD).read_bytes()
    assert sha256(raw) == WORKER_RECORD_SHA256, "Unreviewed Smack worker release record"
    row = json.loads(raw)
    assert row["schemaVersion"] == 1 and row["appId"] == APP
    assert row["sourceRevision"] == WORKER_SOURCE and row["imageRef"] == WORKER_IMAGE
    assert row["channel"] in ("DEV", "MAIN")
    assert row["version"] == "0.11.24" + ("-dev" if row["channel"] == "DEV" else "")
    assert row["previousVersion"] == record(root)["version"]
    assert row["releaseNotePrefix"] == WORKER_NOTE
    assert row["compiledCoreVersion"] == "0.11.24"
    assert row["runtimeContract"]["changes"] == [
        {"path": ["services", "app", "image"], "before": IMAGE, "after": WORKER_IMAGE},
        {"path": ["services", "app", "environment", "APP_IMAGE"], "before": IMAGE, "after": WORKER_IMAGE},
        {"path": ["services", "app", "environment", "APP_VERSION"], "before": row["previousVersion"], "after": row["version"]},
        {"path": ["services", "app", "environment", "FIVETRAT_RELEASE_TAG"], "before": row["previousVersion"], "after": row["version"]},
        {"path": ["services", "app", "environment", "APP_REVISION"], "before": SOURCE, "after": WORKER_SOURCE},
    ]
    assert set(row["packageFiles"]) == set(record(root)["packageFiles"])
    validate_worker_publication(root, row)
    return row


def previous_worker_bytes(root, name, raw):
    """Accept exactly the historical or reviewed successor package bytes."""
    if not name.startswith(APP + "/") and name != "README.md":
        return raw
    row = worker_record(root)
    identity = row["readme"] if name == "README.md" else row["packageFiles"][name]
    if sha256(raw) == identity["beforeSHA256"]:
        return raw
    assert sha256(raw) == identity["sha256"], "Unreviewed Smack worker package bytes: " + name
    if name == "README.md":
        before = ('- **5tratSmack** (`' + APP + '`) - `' + row["version"] + '`').encode()
        after = ('- **5tratSmack** (`' + APP + '`) - `' + row["previousVersion"] + '`').encode()
        assert raw.count(before) == 1
        raw = raw.replace(before, after, 1)
    elif name == APP + "/docker-compose.yml":
        for before, after, count in ((WORKER_IMAGE, IMAGE, 2),
                                     (row["version"], row["previousVersion"], 2),
                                     (WORKER_SOURCE, SOURCE, 2)):
            assert raw.count(before.encode()) == count
            raw = raw.replace(before.encode(), after.encode())
    elif name in {APP + "/umbrel-app.yml", APP + "/5tratstore-app.yml"}:
        before = ('version: "' + row["version"] + '"\n').encode()
        after = ('version: "' + row["previousVersion"] + '"\n').encode()
        assert raw.count(before) == 1
        raw = raw.replace(before, after, 1)
        prefix = ('releaseNotes: >-\n  ' + WORKER_NOTE + '\n\n').encode()
        assert raw.count(prefix) == 1
        raw = raw.replace(prefix, b'releaseNotes: >-\n', 1)
    assert sha256(raw) == identity["beforeSHA256"], "Smack worker package rollback differs: " + name
    return raw


def previous_worker_model(app_id, current, root=ROOT):
    restored = copy.deepcopy(current)
    if app_id != APP:
        return restored
    row = worker_record(root)
    contract = row["runtimeContract"]
    if digest(current) == contract["beforeModelSHA256"]:
        return restored
    # The older immutable model is still accepted by the historical guard.
    if digest(current) == record(root)["runtimeContract"]["beforeModelSHA256"]:
        return restored
    assert digest(current) == contract["afterModelSHA256"], "Unreviewed complete Smack worker runtime"
    for change in contract["changes"]:
        node = restored
        for key in change["path"][:-1]:
            node = node[key]
        key = change["path"][-1]
        assert node[key] == change["after"]
        node[key] = change["before"]
    assert digest(restored) == contract["beforeModelSHA256"]
    return restored


_historical_previous_store_model = previous_store_model
_historical_package_version = package_version


def previous_store_model(app_id, current):
    return _historical_previous_store_model(app_id, previous_worker_model(app_id, current))


def package_version(app_id, historical):
    if app_id != APP:
        return historical
    row = worker_record()
    if historical != row["version"]:
        _historical_package_version(app_id, historical)
    return row["version"]


def current_record(root=ROOT):
    historical = record(root)
    row = worker_record(root)
    return {**row, "historicalPreviousVersion": historical["previousVersion"],
            "historicalRelease": historical}


def validate_current_files(root=ROOT):
    validate_files(root)
    row = worker_record(root)
    for name, identity in row["packageFiles"].items():
        path = root / name
        assert stat.S_ISREG(path.lstat().st_mode), "Smack worker package file must be regular"
        assert sha256(path.read_bytes()) == identity["sha256"], "Smack worker package differs: " + name
        assert oct(stat.S_IMODE(path.stat().st_mode)) == identity["mode"]
        previous_worker_bytes(root, name, path.read_bytes())
    assert sha256((root / "README.md").read_bytes()) == row["readme"]["sha256"]
    previous_worker_bytes(root, "README.md", (root / "README.md").read_bytes())
    validate_worker_publication(root, row)
    return current_record(root)


def historical_protected_paths(root, baseline, paths):
    """Admit only exact Smack successor bytes to the wider frozen catalogue."""
    import subprocess
    validate_current_files(root)
    admitted = {name for name in paths if name.startswith(APP + "/")}
    assert admitted == set(worker_record(root)["packageFiles"])
    for name in admitted:
        before = subprocess.check_output(["git", "show", baseline + ":" + name], cwd=root)
        assert sha256(before) == worker_record(root)["packageFiles"][name]["beforeSHA256"]
    return [name for name in paths if name not in admitted]
