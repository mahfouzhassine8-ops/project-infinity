# Infinity 2103529 QA and 2103530 forward recovery

Signed 527 is the exact input. Its working features and all earlier improvements are retained. Recovery 530 uses 527 runtime content with higher Android and Infinity version metadata. It also restores the known 527 shutdown limitation. This is a QA pair. There is no automatic promotion.

## Why 527 still failed

The independent Android 17 test on 527 hit CHECKPOINT_FAILED after 25.356 seconds with two closed flock entries. CScriptInvocationManager::OnExecutionDone in xbmc/interfaces/generic/ScriptInvocationManager.cpp:1196 uses TakeInterpreterRetirement to consume the interpreter completion receipt. The 527 checkpoint later required that very receipt, leaving two proven closes outstanding. The Android timing was missing from the initial host test. Adding the consume call reproduced the same two blockers.

## Two native files changed

- xbmc/platform/android/activity/InfinityScriptPersistence.h records successful retirement on that interpreter’s verified closed-lock entries while the receipt is available. The manager still consumes its receipt just once.
- xbmc/platform/android/activity/InfinityProtectedWrites.h recognizes that per-lock evidence at the final database barrier. File identity, bounded open-handle checks, owner state, admission, child and write checks remain mandatory. The change never dismisses a live duplicate, an unknown close, a pending write or a SQLite transaction.

The 21 focused host cases include both the failing 527 sequence and its corrected counterpart. Live locks, incomplete checks, failed owners and reused invocation IDs remain blocked. The two-file delta and file digests are in ../native.patch and ../inputs.json.

## Reproducibility

| Check | Reference |
|---|---|
| Signed 527 | 239b25cf61df3c17f93184baae68cafd69dcb5836769a2d81ac93670f8b727be |
| Native source | [9d1a5f35](https://github.com/mahfouzhassine8-ops/project-infinity/commit/9d1a5f35ae84ae8758c17f8a750f67cd7829338c) |
| ARM64 | [49204136988](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49204136988) passed with identical imports, exports and libraries. 9,417 of 9,419 native source files are unchanged. |
| Package preparation | [49207034550](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49207034550) at 4f0182651b70dd17524198e0d1ae114d5439d17f |
| QA 529 | [49207925150](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49207925150) at 169d3029e73117040bb244ee79786ce183e57c62 |
| Recovery 530 | [49208574303](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49208574303) at a6ef14369d68227d81a1faafe5fbdd2096118e43 |

Both packages verified against the original certificate d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7 with v1, v2 and v3 signatures. All 7,780 APK member names match 527. Excluding the three signing entries, the only differences are AndroidManifest.xml, assets/experience-component-updates.properties and, for QA only, lib/arm64-v8a/libkodi.so. No owner changed across 17,947 identities. All 7,195 Cobra identities are unchanged. See the preservation receipts for exact payload hashes. No profile data is included.

## Independent Android 17 verification

[Upgrade run 49209180245](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49209180245) passed the 527 to 529 to 530 install-over sequence on Android 17 with ARM64 execution support. The UID, first install time, app data directory and fixture marker survived. The signed QA modules activated.

[Live duplicate run 49209179160](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49209179160/job/151384623829) kept the engine alive and refused shutdown without authorization. Multiple lock blockers remained, so this is evidence of refusal only. The closed-handle job in that run failed to observe the required startup trace on two attempts. Both ended before requesting Exit. The focused retry retained the original trace requirement and increased the disposable emulator log buffer. No production APK or signing input changed for the retry.

[Closed-lock run 49210812114](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49210812114/job/151389853803) on the same signed 529 completed startup and the script. **Normal Exit failed** after 25.215 seconds. Four protected file-lock records still blocked verification, including two ordinary descriptor records and two marked retired. No native writer was active. No checkpoint was saved, shutdown was unauthorized and the engine did not exit. Relaunch could not be tested.

The emulator fixture observed four permission failures out of 274 descriptors during a separate pre-Exit fstat sample. ReconcileClosedFlocksLocked conservatively returns on an incomplete descriptor scan. This is a concrete failure mode, but the sample is not a timestamped capture from inside the checkpoint. It cannot identify the exact descriptors at Exit, explain the two remaining ordinary records, or establish what happens on the Fold. No safety condition was bypassed. The earlier one-shot retirement defect is addressed in isolation. 529 has not passed overall shutdown verification or physical acceptance.
