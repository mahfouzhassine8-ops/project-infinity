# One root-free USB session on the Legion Go 2

Use the existing signed 2103520 installation. If the replacement phone has a different build, stop there. Do not downgrade, reset or restore anything. The utility uses the existing app instrumentation. It has no upload or install function.

1. Save [Infinity-520-Legion.pyz](Infinity-520-Legion.pyz) in Downloads. The Windows PC needs Python 3.10+ and [Android Platform Tools](https://developer.android.com/tools/releases/platform-tools). Either put adb on PATH or extract the official platform-tools folder into Downloads.
2. Connect one unlocked Fold over USB with ADB authorized. Open Windows Terminal in PowerShell and run

   ```powershell
   py -3 "$HOME\Downloads\Infinity-520-Legion.pyz"
   ```

3. Wait for the signed hash check and **Capture running**. Use Infinity normally. If the shell appears, leave it on screen for about 20 seconds. A process already running past the startup trace window may have no startup events. Do not force-stop it. If an older affected entry already exists, its ordinary selection during this same session can supply the navigation decision. Otherwise skip it. No special playback, sample records, or restore is required.
4. Press Enter to finish. At the two optional prompts show only Infinity, with notifications and private information hidden. Type YES for a private screenshot of each display, or press Enter to skip. Each image stays outside the ZIP. Check images before sharing them separately.
5. Review and attach **Infinity-520-review.zip** from the new directory printed by the tool. It contains inventory.json and events.txt. No credentials, account files, watched-store contents, raw URLs, shell dump or raw logcat are requested for sharing. Installed add-on identifiers and version numbers may be personal. Keep the report private.

The utility reads the package identity, external manifests, selected XML and service file hashes, default skin and Chef build fields, and strictly filtered current logs. Android may deny external storage access. An unobserved dependency is not proof of absence. An external manifest or default-profile setting does not establish the active code path or enablement. Runtime diagnosis requires the same engine PID, native TID, invocation and monotonic time. The observer runs up to 20 minutes. An empty trace or owner zero is inconclusive.

## Reproduce from the repo

From this directory run `python package.py PATH_TO_SIGNED_520.apk OUTPUT.pyz` and `python test_device.py OUTPUT.pyz`. The test double uses a POSIX host. The distributed archive includes the two retained 520 filters verbatim. A separate strict filter retains the remaining fixed-format 520 startup milestones, including GIL restore and admission refusals. SHA-256 of the tested archive is `46349f6d33ac44c4ed21e3e58337da71010ee8346a32406e0b4a06aec9df4723`.
