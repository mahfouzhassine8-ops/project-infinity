# Infinity 2103523 startup QA and 2103524 recovery

**Fold acceptance is pending.** This candidate addresses an import lock failure reproduced under controlled cancellation. The Fold trace showed incomplete interpreter startup but did not identify the lock owner. The experiment does not prove every Empty Shell recurrence has this cause. The original 521 failure remains recorded.

## Installation

[Download QA 523](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49102555539/artifacts/16670579951) and extract the APK. Use Android's Update option over the existing installation. Keep [recovery 524](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49102938351/artifacts/16672020876) in reserve. The GitHub downloads require repository access. Both files use package `com.projectinfinity.kodi` and the single permanent signing certificate. No uninstall or profile reset is needed. Avoid updating during a save or while a shutdown checkpoint is unresolved.

Recovery restores 521 application content with a higher version code. It does not rewind profile data or remove the original 521 startup risk. Installing it prevents a normal update back to 523.

| File | Extracted APK SHA-256 |
| --- | --- |
| QA 2103523 | `1d2b8aa11c98ccbfacdac57d62e3c22569b6739c19d4df92f61ffb283f686023` |
| Recovery 2103524 | `0e112d5a4bc159efc97014d5196ffa63f3380bff8532d5c3fb5d5cdaa4941cbd` |

The installed 521 input hashes to `b485b8cf539aa20d416a3a7cd09dc8c56e19ae2c2486b543101cb8b971c5d83f`. The original signing certificate SHA-256 is `d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7`. APK v1, v2 and v3 verification passed for both outputs.

## Why this change

A delayed child import can outlive the main service script. Kodi can queue SystemExit during a wait for CPython's process-wide import lock. The child can acquire the lock and receive that exception before Python enters the cleanup region. The original host reproduction then left the lock owned by a dead thread. Only one of 23 subsequent workers completed. A second interruption on the idle parent could prevent observer cleanup.

* [Kodi patch](native.patch) changes `xbmc/interfaces/python/PythonInvoker.cpp` and the private context in `xbmc/interfaces/python/InfinityPythonPersistence.h`. It arms this path only on ordinary stop escalation in Infinity's engine process. It skips the redundant exit for a parent already waiting on its children with no executing Python frame. It retains cancellation of active scripts and children and the separate checkpoint path.
* [CPython patch](python.patch) changes pinned 3.11.7 `Python/import.c` and `Python/ceval.c`. A stop that becomes pending during the first acquisition unwinds only that new acquisition by the current thread and delivers the original SystemExit. The normal pending-exception code shares the same delivery routine. The change does not release a different thread's lock, waive a write check or restart the engine.

[Selected host results](host-results.json) show 23 of 23 workers completed in each of five cases, including a real import wait and cancellation outside import. A synthetic uncommitted SQLite transaction still blocked retirement. The [native receipt](linked-stage.json) and [source hashes](inputs.json) cover the 9,419-entry Kodi source map and both CPython archives. Only 2 Kodi sources and 2 of 214 objects per CPython archive changed. The original SONAME, dependencies, version requirements, 136,120 exports and 944 imports matched.

## Preservation

The QA package changed only `lib/arm64-v8a/libkodi.so`, the manifest version and Infinity's last-updated label. The other 7,774 non-signature members matched 521 byte for byte. Recovery changed the two version entries only, with 7,775 identical payload members. Each signing operation also regenerates signature data. See [QA](qa-evidence/2103523-preservation.json), [recovery](qa-evidence/2103524-preservation.json) and [ownership](qa-evidence/component-ownership.json).

All 17,947 component assignments stayed the same, including 7,195 Cobra identities. Cobra 2103445, Cast sources, DEX, prior Kodi nightly adaptations, Diggz, providers, Search, Watchlist and Continue Playing remain as supplied in 521. No owner profile was used. No other issue is declared fixed. No shutdown test or baseline promotion was performed.

## Build provenance

| Step | Source | GitHub Actions |
| --- | --- | --- |
| Startup fix and ARM64 integration | [323cd363](https://github.com/mahfouzhassine8-ops/project-infinity/commit/323cd363ec5a98254cb73f0b7dd9888184290c79) | [49099430494](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49099430494) |
| Assembly | [c8354939](https://github.com/mahfouzhassine8-ops/project-infinity/commit/c8354939b6396a1c5b621b4e7972439cfe2e344b) | [49101820869](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49101820869) |
| Original QA signing | [b6ea899e](https://github.com/mahfouzhassine8-ops/project-infinity/commit/b6ea899e3037567a6d8c77a181eb84e9fc8c63f6) | [49102555539](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49102555539) |
| Original recovery signing | [dfa02654](https://github.com/mahfouzhassine8-ops/project-infinity/commit/dfa02654be6b23b70f1c0527db5964362c2327a0) | [49102938351](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49102938351) |
| Android 17 install-over and startup | [835a32dc](https://github.com/mahfouzhassine8-ops/project-infinity/commit/835a32dc91a1e4f6c8b5464267a40504c6df467b) | [49103451780](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49103451780) |

The build reused the 521 dependency cache. The one-off native workflow was disabled after producing the verified engine. The existing combined signer handled both registered packages. Its accepted baseline pointer was unchanged.

## Android 17 result and Fold acceptance

The [emulator evidence](qa-evidence/INSTALL-OVER.json) covers a disposable API 37 emulator with ARM64 support, running the actual signed packages. Android accepted 521 → 523 → 524 in place with the same UID, first-install time, data directory and profile marker. The fixture is confined to emulator storage. Neither APK bundles it.

On 523, Command Center started and matched the signed manifest. The synthetic script returned from its main code while its children remained active. Under a normal script stop, the lock holder released the lock and the waiting child received SystemExit after 8.024 seconds without entering the protected body. Two new interpreters then ran their scripts through completion in engine PID 4631. No observer sample loss or startup trace overflow was reported. These IDs and timings are specific to the emulator. No physical thread owner was inferred.

On the Fold, install 523 and use the existing profile. Check that Home populates after launch and that Python-backed items actually open. Note the time if the empty interface returns. No additional repairs to older saved playback destinations are included here.
