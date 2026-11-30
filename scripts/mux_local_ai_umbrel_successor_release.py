"""Admit the existing 0.9.87 publication without rewriting its qualified history."""
import copy
import json
from pathlib import Path
import stat

import mux_local_ai_umbrel_compiled_release as previous
import mux_local_ai_umbrel_087_evidence as evidence

ROOT = Path(__file__).resolve().parents[1]
APP = previous.APP
RECORD_NAME = "MUX-UMBREL-0.9.87-2026-11-30.json"
VERSIONS = {"DEV": "0.9.87-dev", "MAIN": "0.9.87"}
ADMISSION_LOCKS = {'DEV': 'e58bb2f2f29870af3e6740e4bcc28af1904b0d96dc127c7a56346fea765a0992', 'MAIN': '7c067082550d090b320980c4cc15bbd8ef1aebacf2c1279f19196640eba00600'}
IMAGE_REFS = {
    "DEV": "ghcr.io/willitmod/5tratmux-app:0.9.87-umbrel-dev@sha256:8c75c03c80174c67fd1eaedf5028b5ac521ffb60b550227a90322dbeee2064e4",
    "MAIN": "ghcr.io/willitmod/5tratmux-app:0.9.87-umbrel@sha256:fff062362d914279dbbb209b2e9c74ac8e1b2f12066946038f15b83b9328c5a0",
}
LOCAL_AI_IMAGE = "ghcr.io/willitmod/5tratmux-app:local-ai-0.1.11-umbrel@sha256:1d43ac1c696733f4d2eb3097b4c8ea501091be0489921ebf53a44fffe333314f"
SOURCE = {
    "sourceRevision": "07a36c699b9da74614b4fa7e5abfebef9e5f6ced",
    "sourceTree": "0a6956e42c21cb5e665e07dfe8a8b2c2033fabbc",
}
STORE_RELEASE_COMMITS = {
    "DEV": "80068694f882d44401d92ed04e9ae029e59ae5b8",
    "MAIN": "3e05eb57cbe1688c7660f690ac4afa0dce902611",
}
require = previous.require
sha256 = previous.sha256


def canonical_bytes(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def record(root=ROOT):
    path = root / RECORD_NAME
    require(stat.S_ISREG(path.lstat().st_mode), "Successor record must be regular")
    raw = path.read_bytes()
    row = json.loads(raw)
    channel = row["channel"]
    require(channel in VERSIONS and ADMISSION_LOCKS[channel] is not None,
            "0.9.87 successor evidence has not been finalized")
    require(sha256(raw) == ADMISSION_LOCKS[channel], "Unreviewed 0.9.87 successor record")
    old, older = previous.record(root)
    previous.validate_delivery(root, old, older)
    require(row["schemaVersion"] == 1 and row["status"] == "reconciled-existing-publication"
            and row["appId"] == APP and channel == old["channel"]
            and row["version"] == VERSIONS[channel], "Successor identity mismatch")
    require(row["storeReleaseCommit"] == STORE_RELEASE_COMMITS[channel]
            and row["predecessor"] == {"record": previous.RECORD_NAME,
                "sha256": previous.ADMISSION_LOCKS[channel], "delivery": old["publication"]},
            "Retain the exact original store release and qualified predecessor")
    require(row["imageRef"] == IMAGE_REFS[channel]
            and row["localAIImageRef"] == LOCAL_AI_IMAGE and row["source"] == SOURCE,
            "Only the exact reviewed published APP and companion are admitted")
    return row, old


def _previous_bytes(name, raw, row, old):
    if name == APP + "/docker-compose.yml":
        model = json.loads(raw)
        require(model["services"]["server"]["image"] == IMAGE_REFS[row["channel"]]
                and model["services"]["server"]["environment"]["APP_VERSION"] == VERSIONS[row["channel"]]
                and model["services"]["local_ai"]["image"] == LOCAL_AI_IMAGE,
                "Unreviewed successor runtime identity")
        restored = copy.deepcopy(model)
        restored["services"]["server"]["image"] = old["imageRef"]
        restored["services"]["server"]["environment"]["APP_VERSION"] = old["version"]
        restored["services"]["local_ai"]["image"] = old["localAIImageRef"]
        return canonical_bytes(restored)
    if name == APP + "/umbrel-app.yml":
        model = json.loads(raw)
        require(model["version"] == VERSIONS[row["channel"]], "Unreviewed successor manifest version")
        restored = copy.deepcopy(model)
        restored["version"] = old["version"]
        restored["releaseNotes"] = row["previousReleaseNotes"]
        return canonical_bytes(restored)
    return raw


def previous_package_bytes(root, name, raw):
    row, old = record(root)
    require(name in row["packageFiles"] and sha256(raw) == row["packageFiles"][name]["sha256"],
            "Unreviewed successor package bytes")
    restored = _previous_bytes(name, raw, row, old)
    require(sha256(restored) == old["packageFiles"][name]["sha256"],
            "Only the exact approved successor delta may be reversed")
    return restored


def validate_package(root, row, old):
    app = root / APP
    expected_names = set(old["packageFiles"])
    require(not app.is_symlink() and app.is_dir(), "Package directory must be regular")
    actual = {str(path.relative_to(root)) for path in app.rglob("*")
              if not path.is_dir() or path.is_symlink()}
    require(actual == expected_names == set(row["packageFiles"]), "Exact five-file package inventory required")
    for name in sorted(expected_names):
        path = root / name
        mode = 0o755 if name.endswith("hooks/pre-start") else 0o644
        require(stat.S_ISREG(path.lstat().st_mode) and stat.S_IMODE(path.stat().st_mode) == mode,
                "Package files must retain their exact regular modes")
        raw = path.read_bytes()
        require(row["packageFiles"][name] == {"sha256": sha256(raw), "mode": oct(mode)},
                "Successor package bytes changed")
        restored = _previous_bytes(name, raw, row, old)
        require(sha256(restored) == old["packageFiles"][name]["sha256"],
                "Only the three runtime scalars and manifest version/notes may change")
    require(isinstance(json.loads((app / "umbrel-app.yml").read_bytes())["releaseNotes"], str)
            and json.loads((app / "umbrel-app.yml").read_bytes())["releaseNotes"].strip(),
            "Successor release notes are required")


def validate(root=ROOT):
    row, old = record(root)
    validate_package(root, row, old)
    evidence.validate(root, row)
    return row


if __name__ == "__main__":
    print(json.dumps(validate()))
