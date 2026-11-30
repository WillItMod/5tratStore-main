"""Admit the protected 0.9.89 application after its exact 0.9.87 history."""
import copy
import json
from pathlib import Path
import stat
import sys

# Historical catalogue gates load this module by its absolute file path.
# Resolve its trusted sibling validators even in an isolated test process.
SCRIPTS = str(Path(__file__).resolve().parent)
if SCRIPTS not in sys.path:
    sys.path.insert(0, SCRIPTS)

import mux_local_ai_umbrel_successor_release as previous
import mux_local_ai_umbrel_089_evidence as evidence

ROOT = Path(__file__).resolve().parents[1]
APP = previous.APP
RECORD_NAME = "MUX-UMBREL-0.9.89-2026-11-30.json"
VERSIONS = {"DEV": "0.9.89-dev", "MAIN": "0.9.89"}
ADMISSION_LOCKS = {'DEV': '8f859664b32cacb58372ea17f9c96731dab86cd76508d712ef2a711dde6e6f6b', 'MAIN': 'ed3e1dbcfaa881458899cfb57fd362d0b3e729d87aef3a6abbfe6ae64261761a'}
IMAGE_REFS = {'DEV': 'ghcr.io/willitmod/5tratmux-app:0.9.89-umbrel-dev@sha256:26b87fa51b4c44c58470d8b65aa23a6018f3a9592c72e352ef14b3554b846932', 'MAIN': 'ghcr.io/willitmod/5tratmux-app:0.9.89-umbrel@sha256:f0838e56832a4232baf5bc02d993becb58d64053cf2e334037fe13b4261c99ba'}
SOURCE = {
    "sourceRevision": "a4863974db690a78cfc405a489d5481155944a92",
    "sourceTree": "0bf8e6cb3bbc6acd9197a3e45df9c045a8121973",
}
LOCAL_AI_IMAGE = previous.LOCAL_AI_IMAGE
RELEASE_NOTE = (
    "Counts healthy miners excluded from MUX attacks when sizing pool difficulty, "
    "explains unavailable recommendations and external pool eligibility, and separates "
    "the last applied Fleet Router plan from measured delivery. Stopped or deselected "
    "pools are identified without changing saved mining settings. Connected miners "
    "awaiting high-difficulty shares are distinguished from mining faults, while "
    "accepted-share age and real warnings remain visible. The Local AI 0.1.11 "
    "companion, ports, storage and authentication remain unchanged."
)
require = previous.require
sha256 = previous.sha256
canonical_bytes = previous.canonical_bytes


def record(root=ROOT):
    path = root / RECORD_NAME
    require(stat.S_ISREG(path.lstat().st_mode), "0.9.89 release record must be regular")
    raw = path.read_bytes()
    row = json.loads(raw)
    channel = row["channel"]
    require(channel in VERSIONS and ADMISSION_LOCKS[channel] is not None
            and IMAGE_REFS[channel] is not None, "0.9.89 protected publication has not been finalized")
    require(sha256(raw) == ADMISSION_LOCKS[channel], "Unreviewed 0.9.89 release record")
    old, _ = previous.record(root)
    previous.evidence.validate(root, old)
    require(row["schemaVersion"] == 1 and row["status"] == "qualified-protected-release"
            and row["appId"] == APP and row["channel"] == old["channel"]
            and row["version"] == VERSIONS[channel], "0.9.89 release identity mismatch")
    require(row["predecessor"] == {"record": previous.RECORD_NAME,
                "sha256": previous.ADMISSION_LOCKS[channel], "delivery": old["publication"]},
            "Retain the exact 0.9.87 record and bounded publication proof")
    require(row["source"] == SOURCE and row["imageRef"] == IMAGE_REFS[channel]
            and row["localAIImageRef"] == old["localAIImageRef"] == LOCAL_AI_IMAGE
            and row["localAIPlatforms"] == old["localAIPlatforms"],
            "Only the reviewed application may change; retain the exact companion")
    require(row["releaseNotePrefix"] == RELEASE_NOTE
            and isinstance(row["previousReleaseNotes"], str) and row["previousReleaseNotes"].strip(),
            "Retain the previous release notes beneath the exact new release note")
    return row, old


def _previous_bytes(name, raw, row, old):
    if name == APP + "/docker-compose.yml":
        model = json.loads(raw)
        require(model["services"]["server"]["image"] == IMAGE_REFS[row["channel"]]
                and model["services"]["server"]["environment"]["APP_VERSION"] == VERSIONS[row["channel"]]
                and model["services"]["local_ai"]["image"] == LOCAL_AI_IMAGE,
                "Unreviewed 0.9.89 runtime identity or changed companion")
        restored = copy.deepcopy(model)
        restored["services"]["server"]["image"] = old["imageRef"]
        restored["services"]["server"]["environment"]["APP_VERSION"] = old["version"]
        return canonical_bytes(restored)
    if name == APP + "/umbrel-app.yml":
        model = json.loads(raw)
        require(model["version"] == VERSIONS[row["channel"]]
                and model["releaseNotes"] == RELEASE_NOTE + "\n\n" + row["previousReleaseNotes"],
                "Only the reviewed version and additive release notes may change")
        restored = copy.deepcopy(model)
        restored["version"] = old["version"]
        restored["releaseNotes"] = row["previousReleaseNotes"]
        return canonical_bytes(restored)
    return raw


def previous_package_bytes(root, name, raw):
    row, old = record(root)
    require(name in row["packageFiles"] and sha256(raw) == row["packageFiles"][name]["sha256"],
            "Unreviewed 0.9.89 package bytes")
    restored = _previous_bytes(name, raw, row, old)
    require(sha256(restored) == old["packageFiles"][name]["sha256"],
            "0.9.89 rollback must match the exact 0.9.87 package")
    return restored


def validate_package(root, row, old):
    app = root / APP
    require(not app.is_symlink() and app.is_dir(), "Package directory must be regular")
    actual = {str(path.relative_to(root)) for path in app.rglob("*")
              if not path.is_dir() or path.is_symlink()}
    require(actual == set(row["packageFiles"]) == set(old["packageFiles"]),
            "Exact existing package file inventory required")
    expected_directories = {str(parent.relative_to(root)) for name in actual
                            for parent in (root / name).parents if parent != root and root in parent.parents}
    actual_directories = {str(app.relative_to(root))} | {
        str(path.relative_to(root)) for path in app.rglob("*") if path.is_dir() and not path.is_symlink()}
    require(actual_directories == expected_directories, "Unexpected package directory")
    for name in sorted(actual):
        path = root / name
        mode = 0o755 if name.endswith("hooks/pre-start") else 0o644
        require(stat.S_ISREG(path.lstat().st_mode) and stat.S_IMODE(path.stat().st_mode) == mode,
                "Package files must retain exact regular modes")
        raw = path.read_bytes()
        require(row["packageFiles"][name] == {"sha256": sha256(raw), "mode": oct(mode)},
                "0.9.89 package bytes changed")
        require(sha256(_previous_bytes(name, raw, row, old)) == old["packageFiles"][name]["sha256"],
                "Only two runtime scalars and additive manifest metadata may change")


def validate(root=ROOT):
    row, old = record(root)
    validate_package(root, row, old)
    evidence.validate(root, row)
    return row


def historical_protected_paths(root, baseline, paths):
    """Admit only this locked application successor to wider catalogue checks."""
    import subprocess
    validate(root)
    _, old = record(root)
    admitted = {name for name in paths if name.startswith(APP + "/")}
    require(admitted == set(old["packageFiles"]), "Historical MUX package inventory differs")
    for name in admitted:
        raw = subprocess.check_output(["git", "show", baseline + ":" + name], cwd=root)
        require(sha256(raw) == old["packageFiles"][name]["sha256"],
                "Historical MUX package bytes differ from the locked 0.9.87 predecessor")
    return [name for name in paths if name not in admitted]


if __name__ == "__main__":
    print(json.dumps(validate()))
