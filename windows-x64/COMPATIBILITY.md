# Windows QA 1 compatibility and limitations

This is a first Windows package for physical evaluation. The following describes
the contents and the intended paths through the code. Runtime behavior is unverified.

## What is integrated

* The native x64 launcher verifies pinned engine and add-on files, sets a private working directory, starts the bundled Windows engine in portable mode and waits for it. It requests the Infinity icon and window title. Internal components, dialogs, process information or crash reports can still display Kodi. Its shared single-instance mutex prevents simultaneous use with stock Kodi.
* Kodi 21.3 uses Direct3D 11, DXVA2 where supported, Windows audio selection, window resizing, fullscreen, multiple displays and hardware-dependent HDR. The Windows manifest and graphics stack handle scaling. Intel, AMD and NVIDIA, hybrid graphics, high DPI, the Alienware and Legion Go 2 all need physical evaluation.
* Infinity Diggz 1.0.5.285 remains the default. The desktop build resolves the Android fork's responsive list measurements at packaging time for 16:9 and 16:10, including 1280 × 800. Other aspect ratios scale to the nearest canvas. The existing Home, navigation drawer, System Hub, themes, motion, Silent Mode, information panels and playback controls come from the signed skin. The desktop compatibility service reads the Windows app theme. Estuary stays bundled as an engine dependency and recovery skin.
* Keyboard, mouse, trackpad and touch use Kodi input maps. From Home use middle click, a two-finger right swipe or controller Start for the drawer. Xbox uses XInput. Windows DirectInput maps cover common DualSense 054C/0CE6 layouts. Driver-specific names, Bluetooth and USB require testing. There is no haptic, touchpad or adaptive trigger integration.
* Command Center 0.3.5.91, Rails 0.2.8, UI Repair 0.1.23, Watched Bridge 1.0.21, Health Center 2.5.28, Live 0.1.0 and Compatibility Guard 0.7.2 are included. Python is the engine's embedded 3.8 with xbmc.python 3.0.1. Windows uses its own manifest and SHA-256 checks for first-party imports, named locks and same-directory file replacements. These checks do not establish publisher identity.
* Movies and TV Shows can use the local library. Infinity Search uses real Kodi library queries, up to 40 results each for movies, shows and episodes, with the existing search history. Verified provider searches hand off to provider folders. TMDb Helper 6.22.9, the existing Trakt sync module 1.2.8.1, their dependencies and InputStream Adaptive 21.5.25 are bundled. Sign-in, connectivity, metadata availability and playable sources depend on the provider.
* Continue Playing, resume positions, show progress, Next Episodes, watchlist, favorites and playback memory retain their existing data owners. They require real activity, stable identities and resolvable paths. No viewing data is seeded. Provider-specific Downloads need the relevant supported provider and a writable Windows destination.

## Boundaries

1. The official Windows engine lacks the custom Android fork's native provider leases, saved-navigation success tickets, JNI identity service, lifecycle and Essential-First checkpoint interfaces. There is no claim of equivalent close behavior. Android-only lease aggregation is unavailable. Saved provider actions that require missing receipts may be unavailable. Playback, tracked progress and restored routes require owner verification.
2. Umbrella, POV, sports and other profile-installed providers are absent from the QA APK. Their existing routes remain conditional. The Latest Releases extension requires an absent Umbrella build. The Windows fallback uses local recently added items. Provider authentication, online playback, downloads, DRM modules, third-party installations and service availability are unverified. No accounts or credentials are bundled.
3. The Android native ambient sampler, Cast socket and remux library, Android multi-view overlay, picture-in-picture activity, Android refresh and audio hooks, Android crash buffer and Samsung services have no matching desktop implementation. Native Ambient Home sampling is unavailable. Use Windows display and audio settings. Some inherited controls or messages may still refer to Android.
4. Cobra's Android chooser, native player and theme are a separate protected experience. Its current Android launch and playback interfaces have no Windows host. A future separate Windows host could present an approved interface to that experience, but requires owner review before any adapter or player work. No such implementation or shared-runtime change is included.

## Android data import assessment

There is no automatic import or sync. A future supported importer should operate
on a read-only, owner-created export taken with the application closed. Work in
a separate new Windows profile and retain the original backup. Validate Resume
Hub schema 2 in script.infinity.commandcenter/continue-watching.json and match
movies and episodes by stable IDs, season and episode. Reconcile playback
positions, watched flags, watchlists and favorites through the existing owner
or Kodi library API only for unambiguous local matches. Preview conflicts and
require explicit selection. Map Android storage URIs to Windows paths manually.
Use a settings allowlist per add-on version and reauthorize accounts. Reject
raw database swaps, secrets, checkpoint state, binaries, cross-platform path
assumptions and any Cobra data. No Android storage was accessed or modified.
