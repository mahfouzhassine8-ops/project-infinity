# Infinity 2103520 modernization checkpoint · December 12, 2026

**Packaging update** — [Signed QA, forward recovery and Android results](QA-DELIVERY.md). The details below describe the original pre-signing checkpoint.

**Both Fold failures remain open.** The existing signed 2103520 is the development input. It failed physical acceptance for Empty Shell and older Continue Playing entries. 2103514 remains an unchanged historical recovery checkpoint. No successor has been signed, installed or promoted.

## Source and preservation

[Pre-change checkpoint](CHECKPOINT.md) · [Signed-build provenance](../infinity-2103518-empty-shell-20261119/DEVELOPMENT-BASELINE.json) · [Signed build run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/44563736999) · [File hashes](stage-receipt.json)

The signing source is `497981978f880eea79fbc4a5dcd308c7725590e8`. The working branch continues from `6bec1db9`. The APK SHA-256 is `6fde8ec9abe3bd4cf0b6a669fb39f91378d1f3bd9ae56075b97268757df3a3b6`. Independent apksigner verification found one signer, v1/v2/v3, certificate SHA-256 `d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7`.

[Input verification](verify_inputs.py) checked code 2103520 and package com.projectinfinity.kodi, all 7,780 unique members, the 7,770 release-authority hashes with the existing versionCode normalization, seven raw DEX pins and three signature entries. All 9,419 native source files match the retained map. This receipt covers the input and isolated staged files. A successor will require its own complete package comparison.

Only the nine files below are selected as application changes. They apply in disposable staging directories against exact preimages. The branch also includes native-only integration tooling and evidence. No installed file or profile was overwritten. Only the [three authorized registrations](REGISTRATION.md) are eligible for automatic enablement at a future startup. No code change to Cobra 2103445.cobra.1, Cast, Search, settings, Command Center, Health Center, providers, Watchlist, playback history, CPython, persistence guards or existing diagnostic hooks.

| File in the 520 inputs | Selected change and verification |
| --- | --- |
| xbmc/application/Application.cpp | Hold the startup completion event until the last worker finishes using it. Kept all three existing jobs, scheduling and checkpoint ownership. |
| xbmc/guilib/TextureManager.h | Add a read-only frame count that does not acquire a texture reference. |
| xbmc/guilib/TextureManager.cpp | Use that count only when logging the animation memory limit. Host excerpt reproduced one leaked reference before, zero after. |
| xbmc/addons/AddonManager.cpp | Recover three verified, default-disabled packages during Infinity initialization, before service enumeration. |
| xbmc/interfaces/generic/ScriptInvocationManager.cpp | Claim each reusable handle once, revalidate worker ownership at dispatch and replace stale candidates with clean invokers. |
| xbmc/interfaces/generic/LanguageInvokerThread.cpp | Park only between executions. Complete admitted work on its worker during eviction. |
| xbmc/interfaces/generic/LanguageInvokerThread.h | Check ownership and admit restarts under the existing worker mutex. |
| assets/addons/skin.infinity.diggz/unified/DialogVideoInfo.xml | Opt-in movie/show auto-info fallback with an existing TMDb ID, Portal enabled and legacy ExtendedInfo disabled. |
| assets/addons/skin.infinity.diggz/unified/script-skinshortcuts-includes.xml | Gate Movie Portal and TV Portal alternatives behind dependency checks. Append optional TMDbM Trailers and Trending Videos in three Movies projections. |

## Upstream and Diggz

* [Kodi analysis and evidence](native/README.md) and [exact revisions, dependencies and disposition](native/upstream.json). Piers and master were reviewed separately. The initial two adaptations passed isolated C++17 host tests, including late notification, balanced release and ordinary paths. The expanded stage preserves 9,412 other native files byte-for-byte. [Fold evidence](FOLD-REPRODUCTION.md) justified the additional Piers 6050b29d worker handoff adaptation and the first-party registration correction. No CPython, shutdown or service-lock changes were justified. The final GIL holder remains unknown.
* [Diggz inventory and rationale](diggz/README.md). The pinned public catalogue grew from 52 to 55 IDs, with nine version changes. The XML checks confirmed the selectors in upstream source and preservation of the eight original Movies items in each projection. Removing the additions recovered both originals byte-for-byte. Also compared the distributed ZIP entry points against the pinned Git source. TMDbM 1.0.42 ZIP SHA-256 was `bda55e0cd1ac0b91a30cf8761523fa341cb580891979d01025c57deb7d037669` and Portal 10.24.57 was `adbcf932db07329794f75b16aaedf07d6001f346b2ba6df0ded6bfd12fb2ab5d`. No third-party code was installed or run. The conditional route definitions are centralized in [skin.py](diggz/skin.py). The catalogue does not establish which build, skin overrides, widgets, content or services the Fold loads.
* The [scheduled watcher](https://github.com/mahfouzhassine8-ops/project-infinity/commit/fcc3e4ccf6a3e112b2772dfa7cf67c81c9e07243) was deployed separately to the default branch so GitHub can schedule it daily at 13:17 UTC. The obsolete 2103138 reference no longer controls scheduled reporting. Stable, Piers, master and Diggz have individual reports. Nightly subject matches are review hints. Permissions are read-only for repository contents. No automatic issue posts, merges, builds, signing, installation or promotion. The 36 focused checks passed and the [live workflow](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49032424556) produced [reports](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49032424556/artifacts/16641214442).

## Empty Shell

[Physical reproduction and controlled worker test](FOLD-REPRODUCTION.md). Normal Close failed at the required Compatibility Service count. The same engine remained alive and reopening Infinity displayed the failed-save warning. Another on-device session shows a previously initialized Python invoker transferred to a fresh worker. The host test reproduced the ownership violation and confirmed the corrected dispatch. Neither result proves that the Fold can now start and reopen reliably.

The [earlier incident](../infinity-2103518-empty-shell-20261119/INVESTIGATION.md) involved PID 3093 and TIDs 4389 and 4475. These IDs cannot be assigned to a new 520 process. No 520 Terminal session was collected on the previous Fold. The controlled 350 ms mutex wait establishes a possible path only.

In the exact native source, `xbmc/interfaces/python/PythonInvoker.cpp:290–311` brackets initial GIL acquisition, calls Py_NewInterpreter at line 301, records its return at 303 and then takes the persistence ledger during InitializationProgress at 308. GIL restoration and Kodi initialization follow at 333–351. A wait at `InfinityProtectedWrites.h:201` between create and return could be consistent with standard stream setup via `InfinityPythonWriteHooks.h:729`. A wait at `InfinityScriptPersistence.h:176` after a successful return would identify subsequent bookkeeping. The mutex guard site alone does not identify the full call stack or GIL holder.

[Offline correlation](review_events.py) uses engine PID, native event TID, invoker, monotonic microseconds and mutex ticket. It checks the source map and site line, preserves owner and waiter completion records where available, and separates admission refusals and trace loss. The log drain thread can differ from the worker. A zero owner, incomplete interval, overflow, or silent observer cannot prove deadlock. The original filters omitted some existing stages. The extra host filter now retains all 51 exact source markers without free-text log messages. Controlled tests covered late drain, cross-PID isolation, return before bookkeeping, absent owner, completion, loss, unknown stages and private text.

## Older Continue Playing saves

[18 controlled decisions](legacy-results.txt) · [Fixture and assertions](legacy_cases.py). All cases executed extracted signed functions against in-memory records, a mocked Kodi player and a cancelled test chooser. No profile writes or real playback occurred.

Under `assets/addons/script.infinity.commandcenter/` the Home choice comes from `infinity_modules/uirepair/runtime.py:188–262`. In `plugin.py:272–290`, a remembered success with a stored route is checked before the original target at 248–269. In `saved_navigation.py:509–538`, failure history, fingerprint drift or invalid provider proof on that remembered choice force recovery. Revalidation at 679–727 can report a usable typed Helper resolver and still repeat the remembered rejection. This explains why seeing a resolver in the trace does not prove it was dispatched.

| Controlled input, each with Resume and Play from Beginning | Result |
| --- | --- |
| Typed-only TMDb, top-level TMDb, or unapproved original producer with validated movie identity | Helper reached the player double with 87.125 and 0 seconds respectively. No unsupported provider was approved. |
| Remembered failure, altered fingerprint or changed source pin | Three distinct rejection decisions. Recovery before native attempt. |
| Failed Helper fingerprint or preferred Helper failure threshold | Existing safeguards retained. No replay. |
| Player raises on dispatch | Dispatch failure recorded separately from preflight recovery. |

A verified native failure ticket would instead show that a destination was attempted. A dispatch return alone cannot confirm playback. The old Fold's exact branch is still unknown. No change to failure memory, identity validation, checkpoints or provider rules was made. If a Command Center compatibility change becomes necessary, present the exact dependency for owner approval first.

## Replacement Fold

The [USB session](inspection/README.md) ran on the Legion under Windows against the authenticated Android 17 installation. It identified skin.infinity.diggz 1.0.5.275, Xenon 5.3 and Xenon2 430.99.32. Both displays showed an empty Movies Latest Releases feed, populated movie add-ons and a Continue Watching card. [Registration](REGISTRATION.md) explains how the feed could be unavailable before Python dispatch. Portal and TMDbM were absent. The legacy ExtendedInfo manifest failed XML parsing. No third-party component was installed.

The original saved-record file was private to the application. Android denied its contents. No corresponding navigation decision was captured. Umbrella 6.8.04 and POV 6.12.08 matched one of seven files each in the relevant installed contract sets. Seren 4.3.214 matched seven of seven. This can explain a limited chooser. It cannot identify the original rejection branch. No permission, record, contract or recovery behavior was changed.

## Native integration

The [initial run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49039050258) compiled and linked, then failed strict symbol equality. All 15 removals and 10 additions were weak definitions. The logging and formatting templates differed after the reuse log and unsigned texture count changed. The worker constructor received a non-const shared pointer reference, two helper methods became external symbols and an explicit lock call added another symbol.

[55238a10](https://github.com/mahfouzhassine8-ops/project-infinity/commit/55238a1080d4d1fe387670f854c4e81518dc89ba) restores the original debug logging argument types, texture count type and const reference. It scopes the worker lock to the parked interval, keeps the new functions internal and retains the original member order. The changed texture and worker checks passed. The [second run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49042006963) passed the same ABI gate and retained the dependencies. It produced the [native library archive](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49042006963/artifacts/16646514731) and [source and compilation evidence](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49042006963/artifacts/16647117769). The library archive is for engineering reuse only. It is not an installable application.

[Independent comparison](verify_linked_stage.py) · [Result](linked-stage.json). GitHub archive SHA-256 `db7e9eeb60b40327d5286b509664bcbed900f60e440d5e902379e0e6fe7e6fb4`. Engine SHA-256 `242bef3f177dd72babbf0ec2556520e7d4cb8bc24a536ceb61b324b0773eeaa9`. The runner's parser returned empty version lists, so the downloaded engine was compared directly with the library inside signed 520 using GNU readelf. All 136,120 exported and 944 imported symbol identities, external data sizes, SONAME, 11 dependencies and three nonempty LIBC version requirements matched. The map matched all 9,419 selected source hashes, including the 9,412 unchanged paths. Only two skin XML files and the Infinity engine are proposed as payload replacements. The 7,777 other input members are outside this stage. There is no newly signed APK to compare yet.

## Pending application verification

1. Use the retained library for application integration. The Fold was left at the save warning during the inspection and the remote workstation subsequently went offline. Do not use Force Close to claim a clean launch.
2. Verify availability of the compatibility participant, services, touch, context menus, layouts, themes, widgets, new choices, older and new playback, both offsets, startup and repeated relaunch, Search, Watchlist, tracking, Stop, Mark Watched and Cast in application-level checks. Run clean shutdown independently. These runtime checks are outstanding.
3. Reserve forward codes through the release registry, compare all source and APK members, verify unchanged Cobra, the original signer and in-place installation with preserved data for the combined QA and forward recovery. Physical Fold acceptance and explicit owner promotion remain separate. No version or release was reserved for this checkpoint.
