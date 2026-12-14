# Infinity 529 · shutdown after a service finishes

The earlier [Account Manager correction](../infinity-2103529-monitor/README.md) targets a missed stop notification. This follow-up targets evidence that can remain outstanding even after that notification, file close and interpreter exit. It preserves the original Diggz service, its renewal behavior, the actual accounts and all mandatory save checks.

## Evidence from unchanged signed 529

[Android 17 run 49217360441](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49217360441) used a disposable emulator, synthetic profile and the signed 529 application. Normal Exit **failed** in 25.525 s. No shutdown authorization was consumed. All 20 post-close observations found the original descriptor gone. Three samples during Exit and one after failure found no named test lock handles among 271 visible handles. The only two blockers were retired service and settings lock records.

Before Exit, the application reported four permission failures during its independent handle scan. All four had readable kernel inode numbers distinct from the test files. The samples do not reveal every instant of the checkpoint. The application's native scan was not instrumented. In the signed source, a single such fstat failure breaks ReconcileClosedFlocksLocked and prevents either retired record from clearing. Injecting that condition reproduced the rejection in isolation.

The owner's earlier Fold failure differed. Its service was still registered. Neither the Android run nor this source change establishes physical acceptance. The APK used in the run does not contain either source correction.

## Source changes

* InfinityProtectedWrites.h now checks the kernel inode on the original, verified lock handle before its actual close. It preserves that evidence only after a successful close, and only on that transaction. A reused descriptor number is preliminary evidence of displacement only if metadata proves a different object occupies that slot. Descriptor reuse was reproduced in isolation. This Android run did not show reuse as the cause.
* InfinityScriptPersistence.h adds one evidence bit to the native resource record. A previously unverified close cannot inherit another close's identity proof.
* During the final independent inventory, a permission denial on an unrelated handle can be resolved only when the original lock's two inode readings agreed, and the restricted handle's kernel inode is readable and different. A matching number blocks even on a different mount. The check reads up to 256 bytes from the process's own kernel metadata per check. No new ordinary descriptor to the target is opened. No file contents or private identifiers are logged by the correction.
* Unknown identity, other metadata failures, incomplete scans, live duplicates, an unverified close or incomplete retirement continue to prevent clearance. No changes to save priorities, timeouts, abort policy, SQLite rules, or termination authorization.

The two deltas together change five of 9,419 verified native source entries. No other project payload was replaced. No change to the installed application, user profile, Cast, Search or Cobra.

## Reproduction and limits

1. Use stage.py with a disposable copy of the pinned 529 tree, the retained 529 map, a new intermediate map path and a new final map path. It replays both deltas and compares every entry.
2. Run descriptor.sh with the monitor-only tree and prior, then the combined tree and candidate. It uses real Linux locks and synthetic kernel errors. The prior tree reproduces the stale record. The combined tree verifies the positive and negative outcomes in host-results.json.
3. In the retained 3.11.7 host environment described in the monitor report, run combined.py with the combined tree and an empty output path. The fixture uses real events, locks, the embedded Python observer and native database barrier. It requires all four synthetic denials to be observed on the final scan. The initial harness used fstat, which missed CPython's 64-bit calls and failed its coverage assertion. The corrected harness wraps fstat64. Only the corrected run counts.
4. No ARM64 build, signing, Android run of the changes, or phone installation occurred in this step. The next engineering checks are a linked ARM64 engine with unchanged external ABI, a disposable Android test of nested service stop and clean same-profile relaunch, and separate refusal with a retained duplicate. Keep any failure visible. In particular check the kernel inode format and availability on Android. A missing reading must block when a restricted handle is present.
