# 2103520 packaged add-on registration

[Reproduction](check_registration.py) · [Authenticated inputs](stage-receipt.json)

Run `python3 -B check_registration.py SIGNED_520.apk NATIVE_TREE NATIVE-SOURCE-MAP.json`. This test compiles the registration loops from the authenticated source, captures statements for fixed test identifiers and applies them only to the original schema in SQLite memory. It substitutes the database driver, system origin string and time, and excludes removal logic. It never opens a device database.

## Why a bundled Home feed can be unavailable

* The signed skin requests `plugin.infinity.latestreleases` for movie and TV feeds in `assets/addons/skin.infinity.diggz/unified/Includes_InfinityHomeUnified.xml` at lines 362–363, 374–375, 386–387 and 403–404. Its add-on manifest, default entry point and identity module are in the APK.
* `xbmc/addons/AddonManager.cpp:56–84,705–733` loads `assets/system/addon-manifest.xml`, discovers packages, synchronizes the installation table and reloads the disabled map. The startup manifest includes Command Center but omits Latest Releases, Health Center, Compatibility Service, Audio Policy, Live and Refresh.
* `xbmc/addons/AddonDatabase.cpp:238–240,414–448,1042–1058` gives an unlisted new entry enabled=0 with the default disabledReason=0 and empty origin. `xbmc/addons/addoninfo/AddonInfo.h:40–49` defines 0 as NONE, 1 as USER, 2 as INCOMPATIBLE and 3 as PERMANENT_FAILURE. Reason 0 alone cannot establish the historical reason for a particular row.
* `xbmc/addons/AddonManager.cpp:631–647` filters disabled entries. `xbmc/filesystem/PluginDirectory.cpp:70–86,456–470,538–553` can fail lookup before dispatch to the provider. Successful interpreter creation cannot make an unavailable plugin discoverable.

## Host findings

The original loops reproduced the six default-disabled entries and the enabled Command Center control. The following comparisons concern a hypothetical manifest entry for Latest Releases only.

| Input state | Unlisted | Optional | Required |
|---|---|---|---|
| Newly registered | Disabled | Enabled | Enabled |
| Existing enabled | Enabled | Enabled | Enabled |
| Existing disabled, no reason | Disabled | Disabled | Enabled |
| Disabled by user, incompatible, or permanent failure | Disabled | Disabled | Enabled even with the pre-existing reason |

An optional entry would not correct existing installations. A required entry can reverse prior choices and put startup at risk if the component is unavailable. Neither policy has been applied. A safe existing-installation correction needs separate authorization for any protected state change, an exact first-party payload check, dependency and compatibility verification, and respect for user and safety decisions. Do not edit the installation database, suppress a failed lookup or disable quarantine. Recheck the actual feed response separately after any authorized correction. This result does not establish an interpreter deadlock or a saved-route failure.
