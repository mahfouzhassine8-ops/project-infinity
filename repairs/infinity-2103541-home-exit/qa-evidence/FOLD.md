# Infinity 2103543 QA verification

## Scope

The starting APK was the original-signed 2103541 installed on the Fold, with SHA-256 91f72cb9b7513d520455add6ebb1f90eefa6b7d35b67031b7a8ca23a7b550244. Its forward recovery remains 2103542. The new QA and recovery keep the same application ID and signing identity. Recovery 2103544 carries 541 behavior with forward-install metadata. The owner decides acceptance.

## Evidence from 541 and targeted checks

* At startup the empty Home wraplist could select TV before Movies. The initial two provider requests took 18,486 ms and 8,566 ms. The fix selects the first Movies entry only on initial population of the matching Android Home list. It preserves restored selection. It does not accelerate the upstream provider.
* Tapping the visible TV neighbor opened Movies on two attempts. The hover calculation accumulated scroll velocity without selecting the tapped slot. The Android Home handler now resolves that rendered slot before running its existing action. The fixture reproduced both wrong launches and checked 5,376 slot cases, motion, empty population, restoration, excluded controls and invalid taps.
* Both regular drawer shortcuts refused the installed Umbrella. Six files had changed in the previously checked source set. The two menu routes now support the exact installed 6.8.04 sources, subject to ten file hashes, enablement, dispatch and route checks. The fixture captured both menu dispatches with a test GUI, rejected changed sources, version, disabled state and post-validation mutations. This adds no title or playback authorization.
* On normal Exit, 541 reported unobserved_raw_buffer_access for Latest Releases. The pinned CPython 3.11.7 and observer reproduced two such calls in NamedTemporaryFile during preview staging. The new cache writer uses exclusive private staging and closes a fully written file before atomic replacement. Collision and short-write cases passed. The observer still detects actual raw access and write failures. No changes to shutdown policy.
* The retained native input inventory matched in 9,417 of 9,419 files. GUIBaseContainer.cpp handles the input and Latest Releases pins. AddonManager.cpp updates the bundled registration. Exports (136,120) and imports (944) matched the prior ABI. See linked-stage.json, native.patch and the three focused result files.

## Signed output and physical installation

The official route produced 2103543 and forward recovery 2103544. Each signature verified locally for v1, v2 and v3 with the existing certificate. All 7,780 APK names matched 541. Of 7,777 payload members, 7,768 matched byte for byte for 543 and 7,772 for recovery. The other three entries are signing records. The signed reports list every delta. Cobra 2103445, Cast, Android DEX, the skin and the shutdown engine source remained unchanged.

The USB Fold was idle on 541 before the update. The signed APK in Windows Downloads and the installed 543 base APK both matched the QA signing receipt. Android accepted install -r, retaining the package UID and first install time. Before opening the app, Continue Playing file inode, length and modification time matched. There was no uninstall, data clearing or forced termination.

## Fold checks on 543

* Home neighbor TV to Movies and Movies to TV both opened the correct populated Discover menus. Both drawer shortcuts also opened their correct populated menus. No titles were played.
* Cold preview generation remained slow. Movies fetched in 34,321 ms, 34,518 ms total. TV fetched in 10,543 ms, 10,749 ms total. Each returned 21 owned entries. The request times overlap. Movies started first in this session. The taps were not instrumented for timing.
* Normal Close Kodi failed in 3,053 ms. The native report had one blocker with errno 2 and no reported Latest Releases raw-buffer error. Health Center removed an expired diagnostic state.json and then its session folder. The child removal lacked proof because the observer saw a concurrent close with unknown target from the CocoScrapers service. The parent removal had positive evidence and only the ten retained session directories remained. The coordinator correctly withheld termination. This is evidence of a concurrency issue, not evidence of corrupt settings or a defective provider.
* APK preparation and signing are independent of these Fold results. Shutdown and first-load latency have not passed. No baseline changed.
