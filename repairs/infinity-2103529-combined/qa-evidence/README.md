# Infinity 531 QA and 532 forward recovery

Install 531 over 529 for the shutdown test. Keep 532 in reserve. It restores 529's engine and application payload with a higher Android version and the matching Infinity update label. Installing 532 prevents reinstalling 531 as an ordinary update. No owner device or real account was used for this verification. Acceptance and promotion remain pending.

## Account Manager and shutdown

On the Fold, 529 timed out with a service lock and settings lock associated with invocation 22. The recorded service was Diggz Account Manager. Its actual monitor ID was not recorded. A nested Python main module can hide that ID. The host test reproduced the missed notification. A separate Android 17 test on [signed 529](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49217360441) failed with retired lock records after all 20 test handles had closed.

531 uses the monitor's retained native invocation ID if its ordinary ID is missing, including monitors that register after the targeted stop. It keeps Account Manager, its account settings and its renewal behavior intact. The file check can distinguish an already-reused descriptor and an unrelated descriptor whose normal metadata lookup Android denies. Only positive kernel identity evidence can exclude the latter. A duplicate, missing proof, failed operation, outstanding buffer or SQLite transaction must still block an unsafe exit. No change to the timeout or save priorities.

## Android 17 verification

[Install-over and startup](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49254891282) verified 529 → 531 → 532 with the same Android UID, data directory, original installation time and profile marker. The 531 startup check verified the active signed module set. The independent [Exit checks](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49254891330) used 531 with synthetic profiles on separate Android 17 emulators running the ARM64 library.

| Case | Observed result |
|---|---|
| Nested service with an open singleton lock | Waiting → stop received → lock closed. Exit completed in 7.423 s. Engine 4694 terminated and relaunched as 5238. |
| Closed locks with four denied metadata lookups | All four belonged to other inodes. Exit completed in 10.243 s. Engine 4587 terminated and relaunched as 5099. |
| Duplicate lock deliberately left open | Exit refused at 25.365 s. The engine stayed alive, with a protected lock blocker and no shutdown authorization consumed. |

Both successful exits had durable sealed essential writes, zero blockers and a verified same-profile relaunch. The evidence establishes engine termination only. Whole-package death was unconfirmed. These timings do not predict Fold performance. Real Diggz account renewal was not exercised.

## Source and release verification

[Native commit b9dd3a70](https://github.com/mahfouzhassine8-ops/project-infinity/commit/b9dd3a70aff57bd348c60b120e25663797a7fb44) retains 9,414 of 9,419 native source files. The changes are LanguageHook.h, PythonInvoker.cpp and XBPython.cpp under xbmc/interfaces/python, and InfinityProtectedWrites.h and InfinityScriptPersistence.h under xbmc/platform/android/activity. The [first link](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49243691898) added one weak template export and was excluded. Using the existing string set with exact decimal inode keys preserved the interface. All 13 descriptor and parser cases and six embedded interpreter cases passed again. The [verified ARM64 link](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49247787134) matched 529's 136,120 exports, 944 imports, shared library dependencies and version requirements.

[Preparation](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49252061316), [531 signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49253004226) and [532 signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49253961648) used the existing original-key workflow. Both APKs passed v1, v2 and v3 verification for com.projectinfinity.kodi. All 7,780 entry names match 529. Apart from the three signature entries, only AndroidManifest.xml (version code), assets/experience-component-updates.properties (Infinity label) and, on 531 only, lib/arm64-v8a/libkodi.so changed. The complete member hashes are in the verification archive. All 17,947 ownership assignments and all 7,195 Cobra entries remain unchanged. Cast, Search, add-ons, UI and the settings schema were preserved. No owner data was inspected or changed during this build.

The historical workflow policy suite still reports the same 22 failures and one error on the unchanged and revised workflows. It contains one-job assumptions and an incomplete mock archive. It is not counted as passing. Separate selection checks preserved the prior 49 feature and 14 shutdown choices. The live workflows ran only the four selected checks.

## Physical acceptance still needed

On the Fold with 531, leave Account Manager enabled, let the usual services initialize, choose Power → Exit and reopen Infinity. Verify normal exit, the same profile and continued access to the existing accounts. No uninstall, account reset or data clear is required.
