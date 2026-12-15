# Normal Exit follow-up on signed 2103543

The 543 Fold run confirmed populated Movies and TV destinations from both the neighboring Home tiles and the drawer. Latest Releases no longer reported the preview-writer blocker on that attempt. Cold Home preview times were still 34,518 ms for Movies and 10,749 ms for TV. The provider directory call accounted for 34,321 ms and 10,543 ms respectively. These overlapped. The initial network and provider latency remains unresolved.

Normal Close Kodi failed after 3,053 ms. The 543 checkpoint showed the following sequence.

* The Health Center service pruned an expired diagnostics session. Its state.json entry had errno 2, absence_verified=0, concurrent_unknown_target, operation=close, writer 24 in script.module.cocoscrapers.
* The removed directory had absence_verified=1, observed_absent, operation=rmdir, writer 21 in script.kodihealthcenter. The directory was absent and the ten retained sessions remained.
* With the leaf receipt missing, the observer could not synchronize the surviving directory through the missing parent and refused to authorize termination. This identifies the reported conflict. The device trace does not identify the exact Python file class or establish that an add-on was faulty.

## Selected correction

Only xbmc/interfaces/python/InfinityPythonWriteHooks.h changed among the 9,419 native files. The existing VerifiedCleanIo check on exact stream types is retained. A close of such a verified clean text or buffered stream with an interpreter context and valid descriptor is classified as a parent of observed calls. The OS file close still invalidates stale descriptor identities. The parent remains admitted and tracked until it returns. There is no general exemption based on file, folder, service, operation name or timing. Actual writes, unrelated conflicting operations, removal checks, durability synchronization, SQLite and shutdown policy remain unchanged.

With CPython 3.11.7, the host fixture interleaved an unrelated file removal in a second native thread with the actual nested close syscall. The original hook rejected the read and buffered cases with the same unknown-target close conflict as on the Fold. After the change, both passed. The write case also passed and verified its contents. Overridden methods, custom streams, pending transactions, dirty buffers, conflicting targets, unknown targets, missing parent evidence, recreated paths and failed fsync remained blocked. This demonstrates a reproducible mechanism. Physical confirmation requires the new build.

## Verification

The signed 543 input SHA-256 is 0dcefb916ce5bf801195d77e9903fa9e63f9206250000df4412cc21aad4d1f5a. ARM64 run 49451383459 used the retained dependencies. The pinned post-build verifier still referred to the previous workflow ID, so its initial invocation rejected the artifact. verify_543.py changes only that ID to 454523957, verified via the repository and the run metadata. The original build inputs and output remained intact. All 136,120 exports, 944 imports, dependencies and version requirements match 543.

## Signed packages

The canonical original-key route produced 2103545 QA and forward recovery 2103546. Both verified locally using APK signature schemes v1, v2 and v3. The package remains com.projectinfinity.kodi with certificate SHA-256 d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7.

The names of all 7,780 ZIP entries matched the original 543 APK. Three signing entries are accounted for separately. Among the 7,777 payloads, 7,774 matched 543 byte for byte for QA. Only lib/arm64-v8a/libkodi.so, AndroidManifest.xml and assets/experience-component-updates.properties changed. For recovery, 7,775 matched and only the latter two changed. Recovery reinstates 543 behavior using a higher code. It is not a subsequent upgrade to apply after QA testing.

The authority comparison checked 17,947 ownership entries, including unchanged Cobra. No provider, Cast implementation, skin, DEX, playback record, user setting, or add-on payload was replaced in 545. No baseline was promoted. See signed.json for the actual run and artifact IDs, the two preservation files for per-member hashes, and SHA256SUMS.txt for the signed APKs and the single-APK delivery ZIPs.

* [ARM64](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49451383459)
* [Package preparation](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49454276426)
* [QA signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49455169668)
* [Recovery signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49455976396)

The Windows download matched the signed 545 APK SHA-256. At the post-signature check the Windows USB inventory reported no connected Samsung phone and ADB reported no devices. 543 remains the last independently confirmed installation. 545 is compatible by package, version and signer. A live install-over and a normal Exit and relaunch on 545 remain pending. No forced termination was attempted. Physical acceptance belongs to the owner.
