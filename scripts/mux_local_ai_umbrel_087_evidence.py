"""Bind the shipped 0.9.87/0.1.11 images to retained, explicitly bounded proof.

This gate inspects retained data only. Native application smoke and companion
model-free checks are retained observations, not new Umbrel installation,
all-architecture inference performance, or physical-miner qualification.
"""
import hashlib
import json
from pathlib import Path
import re
import stat

SOURCE = {"sourceRevision": "07a36c699b9da74614b4fa7e5abfebef9e5f6ced",
          "sourceTree": "0a6956e42c21cb5e665e07dfe8a8b2c2033fabbc"}
SOURCE_PROOF_COMMIT = "760d1f8d61d37df36e0be866e38d710ec749d7f7"
SOURCE_PROOF_ROOT = "outputs/mux087-final-release-proof-20261020"
SOURCE_MANIFEST_SHA256 = "292301e5542f864fbf0a74c740fc8af17ead13dbdc555f056679d516f1474e0d"
IMAGE_REFS = {
    "DEV": "ghcr.io/willitmod/5tratmux-app:0.9.87-umbrel-dev@sha256:8c75c03c80174c67fd1eaedf5028b5ac521ffb60b550227a90322dbeee2064e4",
    "MAIN": "ghcr.io/willitmod/5tratmux-app:0.9.87-umbrel@sha256:fff062362d914279dbbb209b2e9c74ac8e1b2f12066946038f15b83b9328c5a0",
}
LOCAL_AI_IMAGE_REF = "ghcr.io/willitmod/5tratmux-app:local-ai-0.1.11-umbrel@sha256:1d43ac1c696733f4d2eb3097b4c8ea501091be0489921ebf53a44fffe333314f"
PLATFORM_PINS = {
    "DEV": {
        "amd64": {"manifestDigest": "sha256:8b533bbcf854d0fb05606135891994de636e80fc2ee3f59ef0635a9aea35acb7", "configDigest": "sha256:e980bff8fa019f56813aa7667a57047b06850e1914372a6ce69f147ac3e4d810"},
        "arm64": {"manifestDigest": "sha256:c500c540a6133b9d958869b311a2af20874892187fe7ed6d89962c124cf41688", "configDigest": "sha256:c588c90470bd2cc169cb62fe37231c87066e04f8023ea00d5bf90c599129b7bc"},
    },
    "MAIN": {
        "amd64": {"manifestDigest": "sha256:62e214e36801bde8297fa89cfe3ab3e330ec9a05a173959436bc88ee6d8d3638", "configDigest": "sha256:7ef31585a2797e5b3cbcb4ba836be8372931ed3ab2b5c12411de0407c4d8f3e6"},
        "arm64": {"manifestDigest": "sha256:73dd1c1743219258d4257404533ae905d679288405d10ab1948430d6d4ee8d94", "configDigest": "sha256:763fa9d3ebbe2400e97643af1153dcbb844c196a5f04e128e17543e7e5f4fca7"},
    },
}
LOCAL_AI_PLATFORMS = {
    "amd64": {"manifestDigest": "sha256:33fd976093e46271757c52f2cbe6fd5097c0a1141cf384fe4e2851d881450a8e", "configDigest": "sha256:1876e73dd8af2d63286d0e3588b245a09e1ae8ab930ee1aa4c78b11d8d5610b3"},
    "arm64": {"manifestDigest": "sha256:e67e095d87b6c87020785ab63c82ca0e0f451aa7a537ff11ebb02e12bfdc5d96", "configDigest": "sha256:013b202ab399cb11157c88a4c9bdcebfe2f07b3c1653e16d0000bb3f38f79e4a"},
}
# Filled from independently collected exact public graphs and source-proof bytes.
PUBLICATIONS = {'DEV': {'path': 'release-records/mux-087-dev-evidence.json', 'sha256': '98b431d44a8458ebb4da4a6282b3c9d0230e1e871b325b3ca660fd46458aa393'}, 'MAIN': {'path': 'release-records/mux-087-main-evidence.json', 'sha256': 'f799070e3f743c3f8163e755a195c144f57bde2f31c2cce1105ec8c665788638'}}
SOURCE_FILES = {
    "publication/registry.json", "publication/stores.json", "qualification/semantic-binding.json",
    "app/amd64-smoke.json", "app/arm64-smoke.json",
    "companion/amd64-descriptor-review.json", "companion/arm64-descriptor-review.json",
}
QUALIFICATION_SCOPE = {
    "currentRegistryIdentityVerified": True, "allDistributedRuntimeLayersInspected": True,
    "retainedNativeApplicationSmoke": True, "retainedNativeSmokeRelabelledAsUmbrel": False,
    "currentPublishedOperatorSmoke": True, "allArchitectureNativeExecution": False,
    "retainedCompanionModelFreeQA": True, "allArchitectureInferencePerformanceAccepted": False,
    "liveASICAcceptance": False, "liveUmbrelInstallationQualified": False,
    "newModelInferenceInvocations": 0, "physicalMinerActions": 0,
    "historical085QualificationTransferred": False,
}
SEMANTIC_SCOPE = {
    "modelId": "qwen3.5-4b",
    "intentProfileSha256": "33c0e891979599e623f590d180adff28ed3b0a1008698e811beb44bebbc3f819",
    "actualInferenceCases": 2, "qualificationArchitecture": "native-amd64",
    "retainedPredecessorCasesReplayed": 25, "retainedCorpusNewInferenceInvocations": 0,
    "allArchitecturePerformanceAcceptance": False,
}
ORIGINAL_QA_SHA256 = {
    "amd64": "febcaf323d6163a86bb2aad20b9299822c341a6adac3828b5e02df93634be742",
    "arm64": "0545a26ad47f2032bb76d7d653461fb45543c67edd708a72ee07768d710ac08d",
}
SHA256 = re.compile(r"[0-9a-f]{64}")


def require(condition, message):
    if not condition:
        raise AssertionError(message)


def sha256(body):
    return hashlib.sha256(body).hexdigest()


def referenced(root, reference):
    require(isinstance(reference, dict) and set(reference) == {"path", "sha256"},
            "Exact retained evidence reference required")
    parts = Path(reference["path"]).parts
    require(len(parts) == 2 and parts[0] == "release-records"
            and parts[1].startswith("mux-087-") and parts[1].endswith(".json")
            and SHA256.fullmatch(reference["sha256"]), "Unsafe MUX 0.9.87 evidence path")
    directory, path = Path(root) / parts[0], Path(root) / reference["path"]
    require(directory.exists() and not directory.is_symlink() and path.exists()
            and stat.S_ISREG(path.lstat().st_mode), "Evidence must be a retained regular file")
    body = path.read_bytes()
    require(sha256(body) == reference["sha256"], "Retained MUX 0.9.87 evidence bytes changed")
    return json.loads(body)


def _platform_pins(row):
    return {arch: {key: pin[key] for key in ("manifestDigest", "configDigest")}
            for arch, pin in row.items()}


def _source_proof(root, proof):
    source = proof["sourceProof"]
    require(source["repository"] == "WillItMod/5tratMux_Build"
            and source["commit"] == SOURCE_PROOF_COMMIT and source["root"] == SOURCE_PROOF_ROOT,
            "Exact immutable original release-proof source required")
    require(source["manifest"]["sha256"] == SOURCE_MANIFEST_SHA256,
            "Original source-proof manifest must remain byte-identical")
    manifest = referenced(root, source["manifest"])
    require(manifest["sourceCommit"] == SOURCE["sourceRevision"]
            and set(source["retainedFiles"]) == SOURCE_FILES, "Exact retained source-proof subset required")
    retained = {}
    for name, reference in source["retainedFiles"].items():
        require(reference["sha256"] == manifest["files"][name]["sha256"],
                "Original retained source proof was relabelled")
        retained[name] = referenced(root, reference)
        require((Path(root) / reference["path"]).stat().st_size == manifest["files"][name]["bytes"],
                "Original retained source-proof size differs")
    ci = referenced(root, source["ciObservation"])
    require(ci == {"id": 39440854019, "head_sha": SOURCE["sourceRevision"],
            "conclusion": "success", "html_url": "https://github.com/WillItMod/5tratMux_Build/actions/runs/39440854019",
            "event": "pull_request", "status": "completed"}, "Actual reviewed source CI result required")
    semantic = retained["qualification/semantic-binding.json"]
    require(semantic["intentProfileSha256"] == SEMANTIC_SCOPE["intentProfileSha256"]
            and semantic["actualInferenceCasesOnThisProfile"] == 2
            and semantic["qualificationArchitecture"] == "native-amd64"
            and semantic["retainedPredecessorCasesReplayed"] == 25
            and semantic["retainedCorpusNewInferenceInvocations"] == 0
            and semantic["allArchitecturePerformanceAcceptance"] is False
            and semantic["liveMiningAcceptance"] is False and semantic["physicalMinerActions"] == 0,
            "Retained semantic qualification limits must not be expanded")
    qa = referenced(root, source["companionModelFreeProjection"])
    require(set(qa) == {"amd64", "arm64"}, "Both actual model-free companion observations required")
    for arch in ("amd64", "arm64"):
        smoke = retained[f"app/{arch}-smoke.json"]
        require(smoke["architecture"] == arch and smoke["passed"] is True
                and smoke["sourceCommit"] == SOURCE["sourceRevision"]
                and smoke["network"] == "none" and smoke["publishedPorts"] == []
                and smoke["modelInference"] is False and smoke["physicalMinerActions"] == 0
                and smoke["priorContainersPreserved"] is True
                and smoke["checks"]["health"]["version"] == "0.9.87"
                and smoke["checks"]["health"]["channel"] == "MAIN"
                and smoke["checks"]["health"]["ok"] is True
                and smoke["checks"]["responsiveLayoutAssetVersions"] is True
                and smoke["checks"]["statusResponse"] is True,
                "Retain actual native application smoke without relabelling its platform")
        entry, observed = qa[arch], qa[arch]["projection"]
        require(entry["originalSourcePath"] == SOURCE_PROOF_ROOT + f"/companion/{arch}-model-free-qa.json"
                and entry["originalSHA256"] == ORIGINAL_QA_SHA256[arch]
                and manifest["files"][f"companion/{arch}-model-free-qa.json"]["sha256"] == entry["originalSHA256"],
                "Model-free projection must identify its exact original receipt")
        require({key: observed[key] for key in SOURCE} == SOURCE
                and observed["profile"] == SEMANTIC_SCOPE["intentProfileSha256"]
                and observed["networkMode"] == "none" and observed["publishedPorts"] == []
                and all(observed[key] is False for key in ("modelStarted", "modelWeightsMounted",
                    "modelInferenceAccepted", "deploymentAccepted", "dockerSocketMounted", "nativeControllerMounted",
                    "finalSourceRestageRequired", "prototypeOnly"))
                and all(observed[key] is True for key in ("bodyAndActionGuards", "wrongPeerCredentialRejected",
                    "wrongUidPermissionDenied", "installOffRestartOffRemovePreservePreferences", "removedStateRestoredAcrossRestart"))
                and observed["uid"] == "1000:1000" and observed["cpus"] == 2
                and observed["memoryBytes"] == 6442450944 and observed["tmpfsBytes"] == 536870912
                and observed["tmpfsExec"] is True,
                "Retained companion model-free boundaries must remain explicit")
        descriptor = retained[f"companion/{arch}-descriptor-review.json"]
        require(descriptor["architecture"] == arch and descriptor["privateSourceWeightsKeysAbsent"] is True
                and descriptor["finalSourceRestageRequired"] is False
                and descriptor["configurationSha256"] == LOCAL_AI_PLATFORMS[arch]["configDigest"]
                and descriptor["targetDeploymentAcceptanceStillRequired"] is True,
                "Actual protected companion receipt and its deployment limitation required")
    return retained, qa


def _graph(root, graph, image_ref, pins, channel, companion=False):
    require(graph["imageRef"] == image_ref and set(graph["platforms"]) == {"amd64", "arm64"},
            "Exact two-architecture public graph required")
    require("sha256:" + graph["index"]["sha256"] == image_ref.rsplit("@", 1)[1],
            "Raw index must bind the shipped immutable image")
    index = referenced(root, graph["index"])
    require(len(index["manifests"]) == 2, "Exactly two runtime platform descriptors required")
    descriptors = {item["platform"]["architecture"]: item for item in index["manifests"]}
    require(set(descriptors) == set(pins), "Exact native architecture set required")
    resolved = {}
    for arch, pin in pins.items():
        evidence = graph["platforms"][arch]
        require("sha256:" + evidence["manifest"]["sha256"] == pin["manifestDigest"]
                and "sha256:" + evidence["configuration"]["sha256"] == pin["configDigest"],
                "Exact reviewed public runtime manifest/config identities required")
        manifest, config = referenced(root, evidence["manifest"]), referenced(root, evidence["configuration"])
        descriptor = descriptors[arch]
        require(descriptor["platform"] == {"os": "linux", "architecture": arch}
                and descriptor["digest"] == pin["manifestDigest"]
                and descriptor["size"] == (Path(root) / evidence["manifest"]["path"]).stat().st_size
                and manifest["config"]["digest"] == pin["configDigest"]
                and manifest["config"]["size"] == (Path(root) / evidence["configuration"]["path"]).stat().st_size
                and config["os"] == "linux" and config["architecture"] == arch,
                "Public descriptor graph, byte sizes and architecture must correlate")
        actual = config["config"]
        require(actual["User"] == "1000:1000" and not actual.get("Volumes") and not actual.get("OnBuild"),
                "Protected runtime user and image mounts must remain exact")
        labels = actual["Labels"]
        if companion:
            require(actual["Entrypoint"] == ["/usr/local/bin/local-ai-supervisor"]
                    and labels["com.5tratmux.closed-source-runtime"] == "true"
                    and labels["com.5tratmux.local-ai.producer-commit"] == SOURCE["sourceRevision"]
                    and labels["com.5tratmux.local-ai.licence-required"] == "false"
                    and labels["com.5tratmux.local-ai.packaging"] == "umbrel",
                    "Reviewed compiled companion producer and runtime identity required")
        else:
            env = dict(value.split("=", 1) for value in actual["Env"])
            require(actual["Entrypoint"] == ["/app/5tratmux"]
                    and labels["com.5tratumos.closed-source-runtime"] == "true"
                    and labels["org.opencontainers.image.version"] == "0.9.87" + ("-dev" if channel == "DEV" else "")
                    and env["APP_CHANNEL"] == channel and env["MUX_PLATFORM"] == "umbrel"
                    and env["STATE_DIR"] == "/data/state", "Exact protected Umbrel application identity required")
        resolved[arch] = manifest, config
    return resolved


def _protection(root, proof, application, companion, retained, qa):
    audits = referenced(root, proof["currentLayerProtection"])
    require(set(audits) == {product + "-" + arch for product in ("DEV", "MAIN", "LOCAL_AI")
            for arch in ("amd64", "arm64")}, "All six shipped runtime variants require a layer inspection")
    for product, graph in ((proof["channel"], application), ("LOCAL_AI", companion)):
        for arch, (manifest, config) in graph.items():
            audit = audits[product + "-" + arch]
            pin = LOCAL_AI_PLATFORMS[arch] if product == "LOCAL_AI" else PLATFORM_PINS[product][arch]
            require(audit["source"] == SOURCE and audit["architecture"] == arch
                    and audit["manifestDigest"] == pin["manifestDigest"] and audit["configDigest"] == pin["configDigest"]
                    and audit["imageRef"] == (LOCAL_AI_IMAGE_REF if product == "LOCAL_AI" else IMAGE_REFS[product])
                    and audit["scope"] == "distributed-runtime-layer-protection-only"
                    and all(audit[key] is True for key in ("allHistoricalRuntimeLayersInspected", "allLayerDigestsAndDiffIDsVerified",
                        "applicationPythonSourcesSourceMapsModelWeightsPrivateKeysAbsent", "noBuildCacheContent"))
                    and all(audit[key] is False for key in ("modelInferencePerformed", "containerExecutionPerformed",
                        "productionTargetsTouched", "inferencePerformanceQualified")), "Actual layer protection and its limited scope required")
            require(len(audit["layers"]) == len(manifest["layers"]) == len(config["rootfs"]["diff_ids"]),
                    "Every distributed historical layer must be inspected")
            for actual, layer, diff_id in zip(audit["layers"], manifest["layers"], config["rootfs"]["diff_ids"]):
                require(actual["digest"] == layer["digest"] and actual["size"] == layer["size"]
                        and actual["diffId"] == diff_id and type(actual["regularFilesInspected"]) is int
                        and actual["regularFilesInspected"] >= 0, "Inspected layer identities must bind raw published bytes")
            if product == "LOCAL_AI":
                descriptor = retained[f"companion/{arch}-descriptor-review.json"]
                require(audit["requiredELFExecutables"] == descriptor["executables"]
                        and [layer["diffId"].removeprefix("sha256:") for layer in audit["layers"]]
                            == [layer["uncompressedSha256"] for layer in descriptor["layersVerifiedAgainstRootfs"]],
                        "Current companion bytes must match its actual original protected archive")
                observed = qa[arch]["projection"]
                require(observed["imageId"] in (descriptor["imageId"], descriptor["configurationSha256"]),
                        "Actual model-free QA must bind the protected companion archive")
            else:
                require(set(audit["requiredELFExecutables"]) == {"app/5tratmux"}
                        and set(audit["requiredStaticAssets"]) == {"app/static/app.js", "app/static/app.css", "app/static/index.html"},
                        "Compiled application ELF and complete browser entry assets required")


def _operator_smoke(root, proof):
    smoke = referenced(root, proof["currentOperatorSmoke"])
    require(smoke["schemaVersion"] == 1 and smoke["kind"] == "mux087-current-published-umbrel-operator-smoke"
            and smoke["result"] == "PASS" and smoke["dockerContext"] == "colima-fivetrat-build"
            and smoke["hostArchitecture"] == "aarch64" and smoke["runtimeScope"] == "operator-auth-version-platform-only"
            and smoke["existingContainersPreserved"] is True and smoke["ownedContainersRemoved"] is True
            and smoke["newNetworksCreated"] == 0
            and smoke["allArchitectureInferencePerformanceAccepted"] is False
            and smoke["liveUmbrelInstallationQualified"] is False,
            "Current published smoke must preserve its isolated operator-only scope")
    require(smoke["protocol"] == {
        "repository": "WillItMod/5tratMux_Build", "sourceCommit": SOURCE["sourceRevision"],
        "path": "scripts/local-ai-free-release-transport.py",
        "sha256": "6e1e2a9635392e619a06ab04ba8f7dddd10415c98fd22a3f56594a06fbf0f86f",
        "function": "verify_umbrel_startup",
        "transportAdaptation": "network-none-loopback-http-through-owned-container-exec"},
        "Current image smoke must follow the reviewed operator-auth protocol")
    expected = {(channel, arch) for channel in ("DEV", "MAIN") for arch in ("amd64", "arm64")}
    require(len(smoke["rows"]) == 4 and {(row["channel"], row["architecture"]) for row in smoke["rows"]} == expected,
            "All four exact published application variants require actual smoke")
    for observed in smoke["rows"]:
        channel, arch = observed["channel"], observed["architecture"]
        version = "0.9.87" + ("-dev" if channel == "DEV" else "")
        pin = PLATFORM_PINS[channel][arch]
        require(observed["runtimeManifestDigest"] == pin["manifestDigest"]
                and observed["imageConfigDigest"] == pin["configDigest"]
                and observed["inspectedRuntimeConfigAndDiffIDsMatchPublished"] is True
                and observed["execution"] == ("native-arm64" if arch == "arm64" else "amd64-via-rosetta-on-arm64")
                and observed["version"] == version and observed["healthVersion"] == version
                and observed["healthChannel"] == channel and observed["healthPassed"] is True,
                "Exact current runtime identity and actual execution architecture required")
        require(observed["network"] == "none" and observed["publishedPorts"] == []
                and observed["hostBindMounts"] == [] and observed["readOnlyRootfs"] is True
                and observed["capDrop"] == ["ALL"] and observed["noNewPrivileges"] is True
                and observed["temporaryStateOnly"] is True and observed["cleanupComplete"] is True
                and observed["unauthenticatedPlatformStatus"] == 401
                and observed["generatedPasswordLoginStatus"] == observed["authenticatedPlatformStatus"] == 200
                and observed["standaloneCapability"] is True and observed["localAiLicenceRequired"] is False
                and observed["paidRoutingLicenceRequired"] is True
                and observed["companionStarted"] is False and observed["modelStartedOrDownloaded"] is False
                and observed["modelInferenceInvocations"] == observed["physicalMinerActions"] == 0
                and observed["productionTargetsTouched"] is False,
                "Actual isolated auth/licence boundary and complete cleanup required")


def validate(root, row):
    channel = row["channel"]
    require(channel in IMAGE_REFS and PUBLICATIONS[channel] is not None,
            "0.9.87 evidence is not independently finalized")
    require(row["publication"] == PUBLICATIONS[channel], "Exact independently retained 0.9.87 evidence required")
    proof = referenced(root, row["publication"])
    require(row["source"] == SOURCE and row["imageRef"] == IMAGE_REFS[channel]
            and row["localAIImageRef"] == LOCAL_AI_IMAGE_REF
            and _platform_pins(row["platforms"]) == PLATFORM_PINS[channel]
            and _platform_pins(row["localAIPlatforms"]) == LOCAL_AI_PLATFORMS,
            "Current images and source require their own exact evidence")
    require(proof["schemaVersion"] == 1 and proof["kind"] == "mux087-retained-release-and-current-image-evidence"
            and proof["channel"] == channel and proof["version"] == row["version"]
            and proof["source"] == SOURCE and proof["imageRef"] == row["imageRef"]
            and proof["localAIImageRef"] == row["localAIImageRef"], "Current evidence identity mismatch")
    require(proof["qualificationScope"] == QUALIFICATION_SCOPE and proof["semanticScope"] == SEMANTIC_SCOPE,
            "No relabelled or expanded runtime/inference qualification is admitted")
    retained, qa = _source_proof(root, proof)
    published = retained["publication/registry.json"]
    require(published["passed"] is True, "Actual original registry publication receipt required")
    for image_ref in (row["imageRef"], row["localAIImageRef"]):
        tag, digest = image_ref.split(":", 1)[1].split("@")
        require(published["images"][tag]["digest"] == digest
                and published["images"][tag]["anonymousVerified"] is True,
                "Current image must match the original observed publication")
    stores = retained["publication/stores.json"]
    matching = [item for item in stores["stores"] if item["repo"] == "WillItMod/5tratStore-" + channel.lower()]
    require(stores["passed"] is True and len(matching) == 1 and matching[0]["passed"] is True
            and matching[0]["version"] == row["version"] and matching[0]["muxImage"] == row["imageRef"]
            and matching[0]["localAIImage"] == row["localAIImageRef"], "Actual original channel publication must correlate")
    app = _graph(root, proof["imageGraph"]["application"], row["imageRef"], PLATFORM_PINS[channel], channel)
    companion = _graph(root, proof["imageGraph"]["localAI"], row["localAIImageRef"], LOCAL_AI_PLATFORMS, channel, True)
    _protection(root, proof, app, companion, retained, qa)
    _operator_smoke(root, proof)
    return proof
