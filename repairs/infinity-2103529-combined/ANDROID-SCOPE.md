# Android 17 checks for the two 529 shutdown changes

Use signed 529, its proposed successor and the higher-code copy of 529 with the same signer. Use disposable Android 17 profiles with a synthetic marker, signed add-on manifests and dummy lock files. No owner account, credentials or real services are required. The first test is independent of shutdown.

* Install over 529 with the same UID. Check profile marker, startup, active module generation and selected installed file digests. Verify the recovery can install over the candidate with the same UID and marker.
* On separate Android instances select each of the following shutdown scenarios. For positive cases require the original essential-first close policy, native seal and durability receipt, no remaining blockers, observed engine death, same-profile relaunch with a new engine PID and JSON-RPC response.
* Closed. Retire the script with the singleton and all 19 settings handles closed. Record the results of descriptor probing.
* Nested. Use runpy.run_path with the temporary main module, assert that the original ID exists and that the nested module lacks it. Wait for the monitor to be active while holding the singleton, then request normal Exit. Require receipt of the cooperative stop signal and return through normal lock closure, in order.
* Duplicate. Retain a duplicate of the settings lock. Require a retired-file-lock blocker, refusal to authorize termination, and the engine still running.

Record the individual receipts, including any failure. No result establishes performance on a physical Fold or verifies the owner's real account service. Leave the accepted baseline unchanged.
