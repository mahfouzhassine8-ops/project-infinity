"""Prepare both forward APKs with the original component registry and signer."""
from copy import deepcopy
import json
import os
from pathlib import Path
import shutil
import sys
from zipfile import ZipFile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIOR = ROOT / "repairs/infinity-2103518-empty-shell-20261119"
sys.path.insert(0, str(PRIOR))
from mutex_qa_release import (
    AUTHORITY, WORKFLOW, MANIFEST, LABELS, NATIVE, OWNERS, release, owner_bundle,
    require, copy_member, file_sha, load, members, member_delta, ref_blob,
)

BASE = load(HERE / "baseline.json")
APK_SHA = BASE["signed_apk"]["APK_sha256"]
STAGE = load(HERE / "linked-stage.json")
INPUTS = load(HERE / "inputs.json")
KINDS = ("QA", "Recovery")
PREPARED = ROOT / "combined529-prepared"
SIGNED = ROOT / "combined529-signed"


def context():
    release.context(canonical=True)
    require(os.environ["GITHUB_EVENT_NAME"] == "workflow_dispatch", "Manual selection required")
    require(release.git("ls-remote", "origin", "refs/heads/" + release.CANONICAL).split()[0].decode()
            == os.environ["GITHUB_SHA"], "Release authority advanced")
    lock = release.git("ls-remote", "origin", "refs/heads/lock/infinity-2103514-user-approved-baseline-20261117")
    require(lock.split()[0].decode() == "3f79964746c37310e4baeb4f7ea6bae87f0a4380", "Historical lock moved")
    request = load(HERE / "QA-REQUEST.json")
    for path, digest in request["inputs"].items():
        require(file_sha(ROOT / path) == digest, "Staging file changed: " + path)
    require(request["owner_acceptance"] is False and request["foundation"] == "570efa4143e797bca9395c1f5e3c8122a0e01f933a4c219afc8e0b18eee509c2"
            == STAGE["signed_529_sha256"] == BASE["signed_apk"]["APK_sha256"], "Wrong foundation")
    require(INPUTS["baseline"] == BASE["signed_apk"] and request["versions"] == [2103531, 2103532],
            "Unapproved release pair")
    return request


def baseline():
    target = release.unique(release.obtain(BASE["signed_apk"], "combined529-apk"),
                            "Infinity-2103529-Combined-Original-Signer.apk")
    require(file_sha(target) == APK_SHA, "Unexpected signed APK")
    release.signature(target)
    return target


def linked(row):
    require(row["source"] == STAGE["commit"] and row["digest"] == "sha256:" + STAGE["archive_sha256"],
            "Unreviewed engine source")
    root = release.obtain(row, "combined529-arm64")
    proof = load(root / "ARM64.json")
    abi = load(root / "ABI.json")
    engine = root / "libkodi.so"
    pins = INPUTS["native"]
    require(set(pins) == {"xbmc/interfaces/python/LanguageHook.h",
                          "xbmc/interfaces/python/PythonInvoker.cpp",
                          "xbmc/interfaces/python/XBPython.cpp",
                          "xbmc/platform/android/activity/InfinityScriptPersistence.h",
                          "xbmc/platform/android/activity/InfinityProtectedWrites.h"}, "Wrong native scope")
    python = load(root / "CPYTHON.json")
    require(python["archives"] and python["inputs"] == INPUTS["python"]
            and python["sha512"] == INPUTS["python_sha512"] and python == STAGE["python"] == load(HERE / "retained-python.json")
            and all(set(item["changes"]) == {"ceval.o", "import.o"} for item in python["archives"]),
            "Unexpected CPython change")
    require(proof["commit"] == STAGE["commit"] and proof["status"] == "PASS_ARM64_LINK_AND_529_ABI"
            and proof["baseline"] == INPUTS["engine"] and proof["reviewed"] == 9419
            and proof["retained"] == 9414 and proof["symbols"] == STAGE["engine_abi"]["exports"]
            and proof["sha256"] == file_sha(engine) == STAGE["proposed_member_changes"][NATIVE]["after"]
            and not abi["removed"] and not abi["added"] and abi["baseline_depends"] == abi["depends"]
            and abi["baseline_versions"] == abi["versions"] and STAGE["engine_abi"]["version_needs"],
            "ARM64 link or ABI evidence differs")
    mapping = root / "NATIVE-SOURCE-MAP.json"
    require(file_sha(mapping) == proof["staged_map"] == STAGE["staged_map"] and
            proof["staged_map"] == INPUTS["map"] and len(pins) == 5
            and set(STAGE["proposed_member_changes"]) == {NATIVE}
            and STAGE["proposed_member_changes"][NATIVE]["before"] == INPUTS["engine"] and
            all(load(mapping)[name] == pair["after"] for name, pair in pins.items()), "Source delta differs")
    return engine


def expected(kind, version, original, bundles):
    with ZipFile(original) as apk:
        original_manifest = apk.read(MANIFEST)
        original_labels = apk.read(LABELS)
    require(original_labels == b"infinity.last_updated_in=2103529\ncobra.last_updated_in=2103445\n",
            "Unexpected original labels")
    updated = {MANIFEST: bundles.set_version(original_manifest, version),
               LABELS: original_labels.replace(b"2103529", str(version).encode())}
    changes = {name: dict(before=release.digest(before), after=release.digest(updated[name]))
               for name, before in [(MANIFEST, original_manifest), (LABELS, original_labels)]}
    if kind == "QA":
        changes.update(STAGE["proposed_member_changes"])
    return updated, changes


def prepare():
    request = context()
    require("prepared_artifact" not in request and file_sha(ROOT / AUTHORITY)
            == BASE["registry_sha256"], "Registry moved past recovery 530")
    inventory, bundles, authority, guard, _ = release.tools()
    source = os.environ["GITHUB_SHA"]
    run = int(os.environ["GITHUB_RUN_ID"])
    # The signed 529 application is the sole content input. 530 is the
    # last allocated forward recovery and controls registry lineage only.
    head = load(ROOT / AUTHORITY)
    raw = ref_blob(BASE["signed_apk"]["source"], AUTHORITY)
    require(release.digest(raw) == BASE["signed_registry_sha256"] == head["previous_authority_sha256"]
            and head == json.loads(ref_blob(BASE["registry_source"], AUTHORITY)), "Source registry drift")
    base = json.loads(raw)
    require(base["candidate_versionCode"] == 2103529 and head["candidate_versionCode"] == 2103530
            and base["components"]["COBRA"] == head["components"]["COBRA"]
            and base["components"]["MINIMAL_ANDROID_CONTRACT"] == head["components"]["MINIMAL_ANDROID_CONTRACT"],
            "Conflicting authority")
    floor = max(head["candidate_versionCode"], head["last_issued_versionCode"])
    require([floor + 1, floor + 2] == request["versions"], "Version allocation race")
    original = baseline()
    before = members(original, inventory)
    engine = linked(request["engine"])
    owners = release.obtain(request["owners"], "combined529-owners") / "QA" / "components"
    catalog = load(owners / "catalog.json")
    require(catalog == base["bundle_catalog"], "Wrong owner bundle input")
    previous = head
    for kind, version in zip(KINDS, request["versions"], strict=True):
        folder = PREPARED / kind
        output = folder / "components"
        output.mkdir(parents=True)
        apk = folder / f"Infinity-{version}-UNSIGNED.apk"
        replacements, wanted = expected(kind, version, original, bundles)
        with ZipFile(original) as signed, ZipFile(apk, "w", allowZip64=True) as destination:
            if kind == "QA":
                replacements[NATIVE] = engine
            for info in signed.infolist():
                if info.filename not in inventory.SIGNATURE:
                    copy_member(signed, destination, info, replacements.get(info.filename))
        changes = member_delta(before, members(apk, inventory))
        require(changes == wanted, "Unexpected package change")
        work = ROOT / ("combined529-inspect-" + kind)
        actual, code = guard.inspect_candidate(apk, release.jars(), work)
        require(code == version and set(actual) == set(base["payload"]), "Package inventory differs")
        payload = {key: dict(base["payload"][key], sha256=value) for key, value in actual.items()}
        require({k for k in payload if payload[k] != base["payload"][k]} ==
                {"member:" + k for k in wanted if k != MANIFEST}, "Protected content changed")
        proposal = deepcopy(previous)
        updated = deepcopy(catalog)
        updated.update(source=source, release_approved=False)
        for owner, desc in updated["bundles"].items():
            src = owners / desc["file"]
            dst = output / desc["file"]
            if owner in OWNERS:
                metadata = owner_bundle(src, dst, apk, owner, desc, payload, version, source, bundles, inventory)
                desc.update(sha256=file_sha(dst), **{k: metadata[k] for k in ("version","digest","approved_source")})
                proposal["components"][owner] = {k: metadata[k] for k in
                                                ("version","digest","approved_source","settings_schema")}
                proposal["components"][owner]["revision"] = previous["components"][owner]["revision"] + 1
                proposal["bundle_sources"][owner] = dict(
                    run_id=run, build_source=source, artifact=f"Infinity529-Combined-Prepared-{run}",
                    path=f"{kind}/components/{owner}.zip")
            else:
                shutil.copyfile(src, dst)
            bundles.read_bundle(dst, desc)
        (output / "catalog.json").write_bytes(inventory.canonical(updated))
        proposal.update(generation=previous["generation"] + 1, candidate_versionCode=version,
                        last_issued_versionCode=previous["candidate_versionCode"],
                        previous_authority_sha256=inventory.digest(inventory.canonical(previous)),
                        target_owners=list(OWNERS), update_kind="owner_update", payload=payload,
                        bundle_catalog=updated, experience_version_labels={"INFINITY": version,"COBRA": 2103445},
                        workflow_sha256=file_sha(ROOT / WORKFLOW))
        proposal["owner_update_evidence"] = dict(
            owner="INFINITY_529_COMBINED_" + kind.upper(), producer_run=run, producer_source=source,
            baseline_APK_sha256=APK_SHA, unsigned_sha256=file_sha(apk),
            Fold="PENDING_OWNER", accepted_pointer_updated=False, public_release=False,
            verification_toolchain=dict(base["owner_update_evidence"]["verification_toolchain"],
                                        unchanged_original_DEX=True, content_baseline_APK_sha256=APK_SHA))
        authority.transition(previous, proposal, OWNERS)
        authority.verify_evidence(proposal, lambda name: (ROOT / name).read_bytes())
        authority.verify(proposal, actual, version, proposal["generation"])
        guard.validate_runtime_ownership(proposal, work)
        (folder / "AUTHORITY-PROPOSAL.json").write_bytes(inventory.canonical(proposal))
        inventory.save(folder / "PRESERVATION.json", dict(
            result="PASS_EXACT_529_DELTA", kind=kind, source=source, versionCode=version,
            baseline_apk_sha256=APK_SHA, unsigned_sha256=file_sha(apk), changes=changes,
            unchanged=len(before) - len(changes), signing=False, accepted_pointer_updated=False))
        previous = proposal
        print(kind, version, "verified", len(changes), "changed entries")


def registered(request):
    kind = request["kind"]
    version = request["versions"][KINDS.index(kind)]
    root = release.obtain(request["prepared_artifact"], "combined529-approved") / kind
    proposal = load(ROOT / AUTHORITY)
    report = load(root / "PRESERVATION.json")
    require((root / "AUTHORITY-PROPOSAL.json").read_bytes() == (ROOT / AUTHORITY).read_bytes()
            and proposal["candidate_versionCode"] == report["versionCode"] == version
            and report["kind"] == kind and report["result"] == "PASS_EXACT_529_DELTA"
            and report["source"] == request["prepared_artifact"]["source"]
            and report["baseline_apk_sha256"] == APK_SHA, "Registered proposal mismatch")
    return root, proposal, report


def select():
    root, proposal, report = registered(context())
    apk = release.unique(root, f"Infinity-{report['versionCode']}-UNSIGNED.apk")
    require(file_sha(apk) == report["unsigned_sha256"] == proposal["owner_update_evidence"]["unsigned_sha256"],
            "Unsigned bytes changed")
    release.jars()
    with Path(os.environ["GITHUB_OUTPUT"]).open("a") as stream:
        stream.write(f"apk={apk}\ngeneration={proposal['generation']}\nkind={report['kind']}\n")


def verify():
    _, proposal, report = registered(context())
    product = release.unique(SIGNED, f"Infinity-{report['versionCode']}-Combined-Original-Signer.apk")
    certificate = release.signature(product)
    receipt = load(SIGNED / "BUILD-RECEIPT.json")
    require(file_sha(product) == receipt["signed_apk_sha256"] and
            receipt["certificate_sha256"] == release.CERT, "Signed bytes or certificate mismatch")
    original = baseline()
    inventory, bundles, *_ = release.tools()
    before = members(original, inventory)
    delta = member_delta(before, members(product, inventory))
    _, expected_delta = expected(report["kind"], proposal["candidate_versionCode"], original, bundles)
    require(delta == expected_delta == report["changes"], "Signed member mismatch")
    report.update(signing=True, certificate_sha256=release.CERT, signed_apk_sha256=file_sha(product),
                  signed_source=os.environ["GITHUB_SHA"], Fold="PENDING_OWNER")
    inventory.save(SIGNED / "PRESERVATION.json", report)
    (SIGNED / "SIGNATURE.txt").write_text(certificate)
    shutil.copyfile(ROOT / AUTHORITY, SIGNED / "release-authority.json")


if __name__ == "__main__":
    {"prepare": prepare, "select": select, "verify": verify}[sys.argv[1]]()
