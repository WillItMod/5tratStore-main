"""Bind the current 0.9.89 publication to actual local audits and HTTP smoke.

Retained observations prove artifact identity, protected distribution and a
bounded isolated HTTP/operator-auth check. AMD64 is Rosetta execution on ARM64;
no physical miner, live installation, new model inference or performance
qualification is transferred from the predecessor.
"""
import base64
import copy
import hashlib
import json
from pathlib import Path
import re
import stat

import mux_local_ai_umbrel_successor_release as previous

SOURCE = {"sourceRevision": "a4863974db690a78cfc405a489d5481155944a92",
          "sourceTree": "0bf8e6cb3bbc6acd9197a3e45df9c045a8121973"}
REPOSITORY = "https://github.com/WillItMod/5tratMux_Build"
PUBLICATIONS = {'DEV': {'path': 'release-records/mux-089-dev-evidence.json', 'sha256': '758b9475865cd9d316a1bede83eeaa66d1c57a77ac4f5b4828791dc7065f46c3'}, 'MAIN': {'path': 'release-records/mux-089-main-evidence.json', 'sha256': '3e6fdc51c3e80ac848227f9c4641b5fee4d81e3c3a961466755fed2adae420ea'}}
IMAGE_REFS = {'DEV': 'ghcr.io/willitmod/5tratmux-app:0.9.89-umbrel-dev@sha256:26b87fa51b4c44c58470d8b65aa23a6018f3a9592c72e352ef14b3554b846932', 'MAIN': 'ghcr.io/willitmod/5tratmux-app:0.9.89-umbrel@sha256:f0838e56832a4232baf5bc02d993becb58d64053cf2e334037fe13b4261c99ba'}
PLATFORM_PINS = {'DEV': {'amd64': {'manifestDigest': 'sha256:12e3114604b80ad0a8d96e4edda128eee3ce6710882eb1e040460647cf06b2d0', 'configDigest': 'sha256:73a3f59cfd9b7c0eea743a7a104ece11f3b4d6c89d94d21f65e988a48eb1596e'}, 'arm64': {'manifestDigest': 'sha256:af181e0a21c0e1e645b0401a84146dcabccc729ca88748c8462b5db26df9d11c', 'configDigest': 'sha256:51729a3c412e40ce96bf5aecdf377ac6018511fa9c1bf28f24098a133bd6438f'}}, 'MAIN': {'amd64': {'manifestDigest': 'sha256:4f7695d791902d859e4c702dd32e29f5c7179030d80df8bcc87b327cc7d725e4', 'configDigest': 'sha256:427cd371f82ae3216ae2b78d530fada0aa7cad40adedee9876b25eb5abac5e1e'}, 'arm64': {'manifestDigest': 'sha256:2dca7bd185802c2faf2f4e95449ed98a07bf27773acf5168cf795db11b90016d', 'configDigest': 'sha256:42e0c196dde8119113e87e6638ce52454c12f1946500145060468765cfa826a0'}}}
SHA256 = re.compile(r"[0-9a-f]{64}\Z")
DIGEST = re.compile(r"sha256:[0-9a-f]{64}\Z")
INDEX_TYPE = "application/vnd.oci.image.index.v1+json"
MANIFEST_TYPE = "application/vnd.oci.image.manifest.v1+json"
ASSETS = {"index.html", "app.js", "app.css", "network-dns.mjs", "auth.js",
          "standalone-ui.js", "local-ai.mjs", "block-candidates.js", "5tratmux.png"}
SCOPE = {"currentPublicRegistryBytesVerified": True, "allDistributedRuntimeLayersAudited": True,
         "exactNativePayloadPreservedByUmbrelWrappers": True, "currentIsolatedOperatorAuthSmoke": True,
         "arm64Execution": "native-arm64", "amd64Execution": "amd64-via-rosetta-on-arm64",
         "nativeAMD64Qualification": False, "liveInstallationAcceptance": False,
         "physicalMinerActions": 0, "newModelInferenceInvocations": 0,
         "companionChanged": False, "historicalQualificationTransferred": False}


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha256(raw):
    return hashlib.sha256(raw).hexdigest()


def _unique(pairs):
    value = {}
    for key, child in pairs:
        require(key not in value, "Duplicate retained JSON key")
        value[key] = child
    return value


def raw_referenced(root, reference):
    require(isinstance(reference, dict) and set(reference) == {"path", "sha256"},
            "Exact retained evidence reference required")
    name, digest = reference["path"], reference["sha256"]
    require(isinstance(name, str) and re.fullmatch(r"release-records/mux-089-[a-z0-9.-]+\.json", name)
            and isinstance(digest, str) and SHA256.fullmatch(digest), "Unsafe 0.9.89 evidence path")
    directory, path = Path(root) / "release-records", Path(root) / name
    require(directory.exists() and not directory.is_symlink() and path.exists()
            and stat.S_ISREG(path.lstat().st_mode), "Evidence must be a retained regular file")
    raw = path.read_bytes()
    require(sha256(raw) == digest, "Retained 0.9.89 evidence bytes changed")
    return raw


def referenced(root, reference):
    return json.loads(raw_referenced(root, reference), object_pairs_hook=_unique)


def _source(value):
    require(all(value.get(key) == expected for key, expected in SOURCE.items()),
            "Current receipt source/tree differs from the reviewed release")


def _descriptor(root, descriptor, reference):
    raw = raw_referenced(root, reference)
    require(descriptor["digest"] == "sha256:" + sha256(raw) and descriptor["size"] == len(raw)
            and type(descriptor["size"]) is int, "Raw descriptor digest/size mismatch")
    return json.loads(raw, object_pairs_hook=_unique)


def _environment(config):
    entries = [entry.split("=", 1) for entry in config["Env"]]
    require(all(len(entry) == 2 for entry in entries) and len({entry[0] for entry in entries}) == len(entries),
            "Exact unique runtime environment required")
    return dict(entries)


def _identity(config, arch, channel, umbrel):
    require(config["architecture"] == arch and config["os"] == "linux", "Runtime architecture/OS mismatch")
    actual, version = config["config"], "0.9.89" + ("-dev" if channel == "DEV" else "")
    env, labels = _environment(actual), actual["Labels"]
    require(actual["Entrypoint"] == ["/app/5tratmux"] and actual["WorkingDir"] == "/app"
            and not actual.get("Volumes") and not actual.get("OnBuild")
            and labels["com.5tratumos.closed-source-runtime"] == "true"
            and labels["org.opencontainers.image.revision"] == SOURCE["sourceRevision"]
            and labels["org.opencontainers.image.source"] == REPOSITORY
            and labels["org.opencontainers.image.version"] == version
            and labels["com.5tratumos.channel"] == channel
            and env["APP_VERSION"] == version and env["APP_CHANNEL"] == channel,
            "Exact protected application config/source/channel required")
    require(env["STATE_DIR"] == ("/data/state" if umbrel else "/data/ui/state")
            and ((env.get("MUX_PLATFORM") == "umbrel") if umbrel else not env.get("MUX_PLATFORM")),
            "Runtime platform/state directory mismatch")
    if umbrel:
        require(actual["User"] == "1000:1000" and labels["com.5tratmux.platform"] == "umbrel",
                "Umbrel must retain its unprivileged platform identity")


def _build_arguments(value):
    found = {}
    def visit(node):
        if isinstance(node, dict):
            for key, child in node.items():
                if key.startswith("build-arg:"):
                    found.setdefault(key.removeprefix("build-arg:"), set()).add(child)
                visit(child)
        elif isinstance(node, list):
            for child in node:
                visit(child)
    visit(value)
    return found


def _attestations(root, entry, runtime, audit, channel, umbrel):
    attestation = entry["attestationDescriptor"]
    require(attestation["mediaType"] == MANIFEST_TYPE
            and attestation["platform"] == {"architecture": "unknown", "os": "unknown"}
            and attestation["annotations"] == {"vnd.docker.reference.digest": runtime["digest"],
                "vnd.docker.reference.type": "attestation-manifest"}, "Exact runtime attestation descriptor required")
    manifest = _descriptor(root, attestation, entry["attestationManifest"])
    require(manifest["schemaVersion"] == 2 and manifest["mediaType"] == MANIFEST_TYPE
            and len(manifest["layers"]) == 2, "One provenance and one SBOM layer required")
    config = _descriptor(root, manifest["config"], entry["attestationConfig"])
    require(config == {} and manifest["config"]["mediaType"] == "application/vnd.oci.empty.v1+json"
            and manifest["config"].get("data") == "e30=", "Exact empty attestation config required")
    statements = {}
    for key, expected_type in (("provenance", "https://slsa.dev/provenance/v1"), ("sbom", "https://spdx.dev/Document")):
        observation = audit[key]
        layers = [item for item in manifest["layers"] if item["digest"] == observation["blobDigest"]]
        require(len(layers) == 1, "Audited attestation blob missing from raw published manifest")
        statement = _descriptor(root, layers[0], entry[key])
        require(statement["_type"] in {"https://in-toto.io/Statement/v0.1", "https://in-toto.io/Statement/v1"}
                and statement["predicateType"] == expected_type
                and len(statement["subject"]) == 1
                and statement["subject"][0]["digest"] == {"sha256": runtime["digest"].split(":")[1]}
                and observation["subjectRuntimeDigest"] == runtime["digest"], "Attestation subject/type mismatch")
        statements[key] = statement
    statement = statements["provenance"]
    predicate = statement["predicate"]
    build = predicate["buildDefinition"]
    metadata = predicate["runDetails"]["metadata"]["buildkit_metadata"]
    require(build["internalParameters"]["buildConfig"]["llbDefinition"]
            and metadata["vcs"]["revision"] == SOURCE["sourceRevision"]
            and metadata["vcs"]["source"].removesuffix(".git") == REPOSITORY,
            "Maximum provenance must bind exact source/repository")
    dockerfiles = [item for item in metadata["source"]["infos"] if item.get("language") == "Dockerfile"]
    require(len(dockerfiles) == 1, "Exactly one recorded Dockerfile required")
    recipe = base64.b64decode(dockerfiles[0]["data"], validate=True)
    observation = audit["provenance"]
    require(sha256(recipe) == observation["embeddedRecipeSHA256"]
            and observation["sourceRevision"] == SOURCE["sourceRevision"]
            and observation["sourceRepository"].removesuffix(".git") == REPOSITORY
            and observation["maximumBuildGraphPresent"] is True, "Embedded build recipe/source binding mismatch")
    arguments = _build_arguments(build["externalParameters"])
    version = "0.9.89" + ("-dev" if channel == "DEV" else "")
    require(arguments.get("APP_VERSION") == {version} and arguments.get("APP_CHANNEL") == {channel},
            "Build argument version/channel mismatch")
    if umbrel:
        require(arguments.get("BASE_IMAGE") == {observation["immutableBaseImage"]},
                "Wrapper provenance must name the exact immutable native base")
    else:
        require(observation["embeddedRecipeSHA256"] == audit["buildInputs"]["buildRecipeSha256"],
                "Compiler build recipe mismatch")
    sbom = statements["sbom"]["predicate"]
    require(sbom["spdxVersion"] == audit["sbom"]["spdxVersion"]
            and len(sbom["packages"]) == audit["sbom"]["packages"] > 0, "Actual SPDX package inventory required")


def _archive(root, entry, arch, channel, umbrel):
    audit = referenced(root, entry["audit"])
    _source(audit)
    version = "0.9.89" + ("-dev" if channel == "DEV" else "")
    require(audit["schemaVersion"] == 1 and audit["kind"] == "mux-0.9.89-protected-archive-oci-binding"
            and audit["result"] == "PASS" and audit["architecture"] == arch
            and audit["version"] == version and audit["umbrel"] is umbrel,
            "Actual current protected archive audit required")
    inputs = audit["buildInputs"]
    _source(inputs)
    require(inputs["builder"] == "fivetratmac" and inputs["dockerContext"] == "colima-fivetrat-build"
            and inputs["reviewedRecipeSha256"] == "ad4e105871f1e8cac380fed1a1815b3709ae37d11688ddcecfaadfa409cd0642"
            and inputs["buildRecipeSha256"] == "8a44f8be5a134ba5d22fe137675215aa5bd7b590d28ee4d7be944059686d03cf"
            and inputs["onlyRecipeChange"] == "Build-only tmpfs at /root/.cache in final apt-get RUN; no runtime/source changes",
            "Reviewed compiler recipe and bounded cache-only build adjustment required")
    oci = audit["oci"]
    require(all(oci[key] is True for key in ("allBlobDigestsAndSizesVerified", "allBlobsReachable", "exactlyOneRuntimePlatform"))
            and audit["savedArchive"]["configDigestEqualsOCI"] is True
            and SHA256.fullmatch(audit["savedArchive"]["sha256"])
            and SHA256.fullmatch(oci["archiveSHA256"]), "Complete audited OCI/save-archive identity required")
    index = _descriptor(root, oci["root"], entry["index"])
    runtime = oci["runtimeManifest"]
    require(index["schemaVersion"] == 2 and index["mediaType"] == INDEX_TYPE
            and index["manifests"] == [runtime, entry["attestationDescriptor"]]
            and runtime["mediaType"] == MANIFEST_TYPE and runtime["platform"] == {"architecture": arch, "os": "linux"},
            "Exact single-platform attested OCI index required")
    manifest = _descriptor(root, runtime, entry["manifest"])
    require(manifest["schemaVersion"] == 2 and manifest["mediaType"] == MANIFEST_TYPE
            and manifest["config"] == oci["config"], "Runtime manifest/config descriptor mismatch")
    config = _descriptor(root, manifest["config"], entry["configuration"])
    _identity(config, arch, channel, umbrel)
    protection = audit["protection"]
    require(protection["result"] == "PASS" and protection["version"] == version
            and protection["configDigest"] == manifest["config"]["digest"]
            and protection["runtimeConfig"] == config["config"]
            and protection["orderedRootfsDiffIDs"] == config["rootfs"]["diff_ids"]
            and len(manifest["layers"]) == len(config["rootfs"]["diff_ids"]) > 0,
            "Every protected runtime layer/config must bind the actual raw graph")
    require(all(protection[key] is True for key in ("allDistributedLayersAudited", "allLayerDigestsVerified",
                "noApplicationPythonSources", "noSourceMaps", "noApplicationPrivateKeyMaterial"))
            and SHA256.fullmatch(protection["protectedExecutableSHA256"])
            and protection["staticHashes"]["app/5tratmux"] == protection["protectedExecutableSHA256"]
            and all(SHA256.fullmatch(protection["staticHashes"]["app/static/" + name]) for name in ASSETS),
            "Complete layer protection and compiled executable/static hashes required")
    require(audit["limitations"] == {"runtimeExecutionClaimed": False, "modelInferenceClaimed": False,
            "publicPublicationClaimed": False}, "Archive audit limits must remain explicit")
    _attestations(root, entry, runtime, audit, channel, umbrel)
    _runtime(root, entry, audit, config, arch, channel, umbrel)
    return audit, config


def _runtime(root, entry, audit, config, arch, channel, umbrel):
    smoke = referenced(root, entry["runtime"])
    _source(smoke)
    version = "0.9.89" + ("-dev" if channel == "DEV" else "")
    require(smoke["schemaVersion"] == 1 and smoke["kind"] == "mux-0.9.89-isolated-runtime-smoke"
            and smoke["result"] == "PASS" and smoke["architecture"] == arch
            and smoke["version"] == version and smoke["channel"] == channel and smoke["umbrel"] is umbrel
            and smoke["dockerContext"] == "colima-fivetrat-build", "Actual matching current runtime smoke required")
    binding, oci = smoke["binding"], audit["oci"]
    require(smoke["imageDescriptor"] == oci["root"] and smoke["imageID"] == oci["root"]["digest"]
            and binding["format"] == "oci-layout" and binding["providedArchive"] is True
            and binding["archiveSHA256"] == oci["archiveSHA256"]
            and binding["configDigest"] == oci["config"]["digest"]
            and binding["runtimeManifestDigest"] == oci["runtimeManifest"]["digest"]
            and binding["ociRootDigests"] == [oci["root"]["digest"]]
            and binding["runtimeConfig"] == config["config"]
            and binding["orderedRootfsDiffIDs"] == config["rootfs"]["diff_ids"]
            and binding["protectedExecutableSHA256"] == audit["protection"]["protectedExecutableSHA256"]
            and all(binding[key] is True for key in ("inspectedCompleteRuntimeConfigEqualsArchive",
                "inspectedOrderedRootfsEqualsArchive", "imageUnchangedDuringSmoke")),
            "Runtime must execute the exact fully audited OCI config/rootfs")
    metadata = binding["metadata"]
    if metadata["kind"] == "protected-archive-oci-audit":
        require(metadata["sha256"] == entry["audit"]["sha256"],
                "Runtime smoke must bind the actual retained protection receipt")
    else:
        require(metadata["kind"] == "buildx-build-metadata"
                and metadata["sha256"] == entry["buildMetadata"]["sha256"],
                "Runtime smoke must bind the actual retained build metadata")
        build = referenced(root, entry["buildMetadata"])
        require(build["containerimage.digest"] == oci["root"]["digest"]
                and all(build["containerimage.descriptor"][key] == oci["root"][key]
                    for key in ("digest", "size", "mediaType")), "Smoked build metadata OCI identity mismatch")
    execution = smoke["execution"]
    require(execution == {"hostArchitecture": "aarch64", "targetArchitecture": arch,
            "mode": "native-arm64" if arch == "arm64" else "amd64-via-rosetta-on-arm64",
            "nativeTargetExecution": arch == "arm64", "rosettaRegistrationVerified": arch == "amd64"},
            "Actual ARM64/native and AMD64/Rosetta observation boundaries required")
    checks = smoke["checks"]
    require(checks["health"] == {"status": 200, "ok": True, "version": version, "channel": channel}
            and checks["status"] == {"httpStatus": 200, "name": "5tratMux", "version": version, "channel": channel}
            and set(checks["staticAssets"]) == ASSETS, "Actual health/status and complete static smoke required")
    for name, result in checks["staticAssets"].items():
        require(result["status"] == 200 and result["equalsBoundArchive"] is True
                and result["sha256"] == binding["staticHashes"][name]
                    == audit["protection"]["staticHashes"]["app/static/" + name], "Served browser asset differs from audited archive")
    if umbrel:
        require(checks["operatorAuthentication"] == {"unauthenticatedStatus": 401, "generatedPasswordLoginStatus": 200,
            "authenticatedPlatformStatus": 200, "standalone": True, "localAiLicenceRequired": False,
            "paidRoutingLicenceRequired": True}, "Actual Umbrel operator/auth/licensing boundary required")
    require(smoke["isolation"] == {"network": "none", "publishedPorts": [], "hostBindMounts": [],
            "readOnlyRootfs": True, "capDrop": ["ALL"], "noNewPrivileges": True, "temporaryStateOnly": True,
            "temporaryStateOwner": "1000:1000" if umbrel else "0:0", "ownedContainerRemoved": True,
            "otherContainersModified": False}, "Runtime smoke must retain exact isolation and cleanup")
    require(smoke["limitations"] == {"scope": "version-health-static-and-platform-auth-only", "physicalMinerActions": 0,
            "modelInferenceInvocations": 0, "modelStartedOrDownloaded": False, "companionStarted": False,
            "productionTargetsTouched": False, "nativeAMD64QualificationClaimed": False,
            "liveInstallationAcceptanceClaimed": False, "publicationPerformed": False}, "Runtime qualification limits must not expand")


def _wrapper(root, entry, audit, config, arch, channel):
    base, base_config = _archive(root, entry["native"], arch, "MAIN", False)
    identity = audit["wrapperBinding"]
    require(identity == {"nativePayloadExactlyPreserved": True, "orderedRootfsExactlyPreserved": True,
            "completeConfigOnlyExpectedMetadataChanges": True, "baseOCIIndex": base["oci"]["root"]["digest"],
            "nativeBaseProof": identity["nativeBaseProof"], "nativeBaseProofSHA256": entry["native"]["audit"]["sha256"]}
            and audit["provenance"]["immutableBaseImage"].endswith("@" + base["oci"]["root"]["digest"]),
            "Wrapper must bind the current exact native audit and immutable base")
    before, after = base["protection"], audit["protection"]
    require(all(before[key] == after[key] for key in ("orderedRootfsDiffIDs", "protectedExecutableSHA256", "staticHashes")),
            "Wrapper changed the verified compiled payload/static assets")
    expected, actual = copy.deepcopy(base_config["config"]), copy.deepcopy(config["config"])
    version = "0.9.89" + ("-dev" if channel == "DEV" else "")
    expected["Labels"].update({"org.opencontainers.image.version": version, "com.5tratumos.channel": channel,
                               "com.5tratmux.platform": "umbrel"})
    expected["User"] = "1000:1000"
    environment = _environment(expected)
    environment.update(APP_VERSION=version, APP_CHANNEL=channel, MUX_PLATFORM="umbrel",
                       APP_HOST="0.0.0.0", APP_PORT="21222", STATE_DIR="/data/state")
    require(_environment(actual) == environment, "Wrapper changed native runtime environment beyond the exact platform metadata")
    expected.pop("Env")
    actual.pop("Env")
    require(actual == expected, "Wrapper changed native runtime config beyond the exact platform metadata")


def validate(root, row):
    channel = row["channel"]
    require(channel in PUBLICATIONS and PUBLICATIONS[channel] is not None
            and IMAGE_REFS[channel] is not None and PLATFORM_PINS[channel] is not None,
            "0.9.89 artifact evidence has not been finalized")
    require(row["publication"] == PUBLICATIONS[channel], "Unreviewed 0.9.89 publication evidence")
    require(row["source"] == SOURCE and row["imageRef"] == IMAGE_REFS[channel]
            and row["platforms"] == PLATFORM_PINS[channel], "Unreviewed 0.9.89 artifact identity")
    proof = referenced(root, row["publication"])
    require(proof["schemaVersion"] == 1 and proof["kind"] == "mux-089-current-local-publication"
            and proof["channel"] == channel and proof["source"] == SOURCE
            and proof["imageRef"] == row["imageRef"] and proof["scope"] == SCOPE,
            "Exact current publication identity and bounded scope required")
    old, _ = previous.record(root)
    previous.evidence.validate(root, old)
    companion = proof["companion"]
    require(row["localAIImageRef"] == companion["imageRef"] == old["localAIImageRef"]
            and row["localAIPlatforms"] == old["localAIPlatforms"]
            and companion["retainedPublication"] == old["publication"], "Companion must retain its exact historical proof and immutable image")
    raw = raw_referenced(root, companion["currentPublicIndex"])
    require("sha256:" + sha256(raw) == row["localAIImageRef"].rsplit("@", 1)[1],
            "Current tokenless companion resolution must retain the exact published index")
    verification = referenced(root, proof["sourceVerification"])
    _source(verification)
    require(verification["result"] == "PASS" and {item["group"] for item in verification["groups"]}
            == {"python", "local-ai", "node", "web"} and len(verification["groups"]) == 4
            and all(item["result"] == "PASS" and item["commands"] > 0 and SHA256.fullmatch(item["logSha256"])
                for item in verification["groups"]), "Actual full source and packaged-web checks required")
    ci = referenced(root, proof["sourceCI"])
    require(ci["head_sha"] == SOURCE["sourceRevision"] and ci["status"] == "completed"
            and ci["conclusion"] == "success" and ci["html_url"]
                == f"https://github.com/WillItMod/5tratMux_Build/actions/runs/{ci['id']}", "Successful actual current-source hosted CI required")
    publication = referenced(root, proof["publicationReceipt"])
    require(publication["sourceRevision"] == SOURCE["sourceRevision"] and publication["publishedIndex"] is True
            and publication["tag"] == row["imageRef"].split("@")[0]
            and publication["indexDigest"] == row["imageRef"].split("@")[1], "Actual publisher receipt must bind the exact final image")
    raw = raw_referenced(root, proof["index"])
    require("sha256:" + sha256(raw) == publication["indexDigest"], "Raw published index must bind the immutable store image")
    index = json.loads(raw, object_pairs_hook=_unique)
    require(index["schemaVersion"] == 2 and index["mediaType"] == INDEX_TYPE
            and set(proof["platforms"]) == set(publication["platforms"]) == {"amd64", "arm64"},
            "Exactly both published runtime architectures required")
    expected = []
    for arch in ("amd64", "arm64"):
        entry = proof["platforms"][arch]
        audit, config = _archive(root, entry, arch, channel, True)
        pin = {"manifestDigest": audit["oci"]["runtimeManifest"]["digest"], "configDigest": audit["oci"]["config"]["digest"]}
        require(pin == row["platforms"][arch]
                and publication["platforms"][arch]["rootDigest"] == audit["oci"]["root"]["digest"]
                and all(publication["platforms"][arch][key] == value for key, value in pin.items()),
                "Public platform graph and publisher receipt must match the store pins")
        expected.extend([audit["oci"]["runtimeManifest"], entry["attestationDescriptor"]])
        _wrapper(root, entry, audit, config, arch, channel)
    require(index["manifests"] == expected, "Final public index must contain exactly the audited runtimes and their attestations")
    return proof
