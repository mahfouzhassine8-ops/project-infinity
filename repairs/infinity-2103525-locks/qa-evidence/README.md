# Infinity 2103527 QA and 2103528 forward recovery

The only production change in 527 is in the ARM64 engine. Recovery 528 restores the 525 engine with higher package metadata. Both use com.projectinfinity.kodi and the existing signing certificate d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7. No accepted baseline was promoted.

## Failure and correction

Power → Exit on 525 took 25.115 seconds and failed at native_databases. One retired script left 20 exclusive flock entries. No music job or active native writer remained. Both files allowed a shared nonblocking probe afterward. That observation cannot prove their earlier state. A focused CPython 3.11.7 run with the exact original observer reproduced all 20 entries after successful stream closes.

The service uses the valid release-by-close form of flock. The old observer removed receipts on explicit unlock but missed the final close. The two changed headers are listed in ../inputs.json, with the exact delta in ../native.patch.

- xbmc/interfaces/python/InfinityPythonWriteHooks.h binds a tracked lock to the actual descriptor close and checks its outcome.
- xbmc/platform/android/activity/InfinityProtectedWrites.h keeps closed candidates blocked until final admission closes, the interpreter retires, operations and children drain, a complete bounded descriptor scan finds no matching open inode, and the named regular lock file still matches. A failed check preserves the blocker. There is no app-specific exemption.

The isolated host cases cover the 20 original blockers, successful close, explicit unlock, live and duplicate descriptors, descriptor reuse, failed and unverified closes, replaced files, incomplete scans, buffered writes, unsettled child operations and real pending SQLite work. See ../host-results.json.

## Provenance and preservation

| Check | Evidence |
|---|---|
| Signed 525 input | 4270147e0fd56a28054395f0190f0ba6e297134a45fef31cc2f50d2d5d6cc8eb |
| First link | [49195565811](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49195565811) was quarantined due to three extra weak STL exports. No APK used it. |
| ARM64 | [49198464983](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49198464983) at 1305b680ddda9e03ea2ce64d9c7f08d6c154ec6d. All 136,120 exports, 944 imports and required libraries matched. 9,417 of 9,419 native files unchanged. |
| Preparation | [49200614131](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49200614131) at 8a2215745f13b3f55f995e05e27d77bd764bf727 |
| QA signing | [49201221772](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49201221772) at 8cb882c3e0416325ccef68e3b31671757f47f69d |
| Recovery signing | [49201788748](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49201788748) at d79ea527ecfc079a4f199dac85336506f7026ad3 |
| Android 17 upgrade | [49202354294](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49202354294) passed on an API 37 emulator with ARM64 execution support. Verified 525 → 527 → 528, profile marker, package UID, install time, data directory and signed module activation in QA. |

All 7,780 ZIP names match 525. Excluding three signature entries, 7,774 of 7,777 payloads matched byte for byte for QA and 7,775 for recovery. Only AndroidManifest.xml, assets/experience-component-updates.properties and, in QA only, lib/arm64-v8a/libkodi.so differ. All 7,195 Cobra identities and the existing Cast, DEX, add-on and skin payloads were retained. Both APKs verified with v1, v2 and v3 signatures. See the two preservation JSON files for the exact hashes.

## Independent Exit checks

The [initial emulator run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49202353995) failed during synthetic Python fixture execution before requesting Exit. The APK was unchanged for the fixture retry.

The [second run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49203001606) executed the closed-file pattern and **failed**. The two closed lock receipts still blocked Exit for 25.356 seconds. The duplicate case did not finish fixture startup. 527 cannot be considered a verified repair. The full Android invocation manager consumes the interpreter retirement receipt before the database barrier inspects the ledger.
