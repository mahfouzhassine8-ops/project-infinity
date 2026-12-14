# Infinity 2103525 QA and 2103526 forward recovery

Both install over com.projectinfinity.kodi with the original certificate SHA-256 d7adeb68e9341596a02bd3262b737a0f45fc6e771ed7e60285437e833b58c6d7. Neither artifact advances the accepted pointer. The recovery package restores 523 runtime content using higher package and module metadata. It removes the QA changes and is only for recovery.

| Item | Reference |
|---|---|
| Source baseline | Signed 2103523, 1d2b8aa11c98ccbfacdac57d62e3c22569b6739c19d4df92f61ffb283f686023 |
| Search contracts and Home projection | c08d2d17 and 7bceb55b |
| Android music scanner | cd80430e, [ARM64 link](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49187879199) |
| Assembly | 2635fcb7, [unsigned preparation](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49190063777) |
| [525 signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49190860143) | ea72b1fd, APK 4270147e0fd56a28054395f0190f0ba6e297134a45fef31cc2f50d2d5d6cc8eb |
| [526 signing](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49191338884) | 41d4ea90, APK a0dccf4f9e3a1defa3c097c5af9551578fd9d8fd6d2888831a1eb122f1b8e04b |
| [Android 17 upgrade](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49191934195) | 6f11b922, 523 → 525 → 526 retained the UID, installation date, data directory and profile marker. QA booted with its signed modules. |
| [Independent music Exit](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49193261007) | 8159a866, the same signed QA on Android 17 scanned one synthetic FLAC. Normal Exit took 6,293 ms with no unknown jobs or essential blockers. Writes sealed and durable. The engine exited, the scanned song survived, and SQLite quick_check passed. Whole-package termination was unconfirmed. |

The [first independent run](https://github.com/mahfouzhassine8-ops/project-infinity/actions/runs/49191935026) stopped during emulator transport setup. Its second attempt failed to observe the new song before Exit. Only the test fixture, emulator transport handling and evidence collection changed for the later run. The app was never rebuilt for these retries. The synthetic profile has no owner-installed services. Neither emulator test establishes physical acceptance.

## Boundaries

The three Command Center inputs are plugin.py for Home progress projection, infinity_search.py for verified Search dispatch and NAVIGATION-CONTRACTS.json for Search eligibility. The other changed members are the module version, module index and its signature, package manifest, Infinity update metadata and libkodi.so. The two native edits are recorded in native.patch. Only the Android Infinity scan using its stock queue becomes optional. In-progress song replacement, the database barrier and unknown jobs retain protection. A pending write or lock can still block Exit.

The two preservation files list all payload changes and SHA-256 values against 523, excluding generated APK signing records. All 7,768 remaining QA payload members matched. The owner inventory matched all 17,947 assignments, including 7,195 unchanged Cobra identities. No change to Cast, provider code, DEX, shutdown deadlines, database rules or the Python startup patch. Raw signer output includes the existing JAR warnings for Android metadata. APK v1, v2 and v3 verification passed on both artifacts. The independent folder-level and native checks are in the parent directory.
