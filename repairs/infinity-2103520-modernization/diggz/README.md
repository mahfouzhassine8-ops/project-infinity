# Diggz compatibility matrix

The [repository v29 installer](https://diggz1.me/diggzrepo/Diggz_Repo.zip) SHA-256 7946e70687ecc7b4cec4d2ad57887366d31f9966e88a5aa7797b4de5fee9d251 declares the [Omega index](https://github.com/nebulous42069/Omega/blob/6ab40f015114afff081b930059627fd828754810/omega/zips/addons.xml). Compared the [catalogue available at 520 signing](https://github.com/nebulous42069/Omega/blob/e5f1b01fb2e52cffa4907168ddbb75a4eb8ffe36/omega/zips/addons.xml) with that pinned revision. This is public repository evidence. Neither catalogue identifies what was installed on either Fold.

| Source | Change | Consequence for 520 |
|---|---|---|
| Repository | 52 → 55 IDs, three additions, nine version changes, no removed IDs | No evidence justifying deletion, provider substitution or bulk upgrades. |
| skin.xenon2 430.99.32 → .35 | 16x9/DialogVideoInfo.xml moves from script.extendedinfo to script.diggzportal. Changes also touch the native selector, widget variables, shortcuts and setup. | The signed Infinity unified/DialogVideoInfo.xml still handles only the older auto-info script. Never import Xenon layouts or its generated shortcuts. |
| script.diggzportal 10.24.57 | script.py parses info and forwards to resources/lib/process.py:543,568. addon.xml registers its own context menu. | Added a conditional auto-info fallback for movies and shows carrying a TMDb ID, only with the existing opt-in setting and legacy script disabled. No owner of existing More Info or context actions changes. No title lookup or episode-to-show inference. |
| tmdbm.trailers 1.0.42 | resources/lib/default.py:93–101 dispatches modes to resources/lib/router.py:423,457. The index also adds plugin.video.imdb.trailers 2.1.23. | Append TMDbM Trailers and Trending Videos only to the three existing Movies submenu projections when the video plugin, InputStream Adaptive and Requests are enabled. Existing IMDb Trailers, trailer bridge and player controls stay in place. |
| skin.auraflix 2.1.12 → 2.1.160 | GUI 5.18.0, Python add-on API 3.0.2, Skin Shortcuts 3.0.6. | 520 provides GUI 5.17.0 and Python add-on API 3.0.1. This is a manifest incompatibility, not a reason to replace Python or change the SDK declarations. |
| AutoWidget 3.7.1 → 3.7.1.6 | resources/lib/menu.py handles absent sources during merged-widget setup. | Check actual installed source IDs and groups. Do not synthesize widgets or replace the 250 static AutoWidget URL occurrences in the packaged unified layout. |
| Playlist Browser 2.8.17 → 2.8.20 | Internal source ordering and resolver changes. | No proven incompatibility of the 22 packaged URL occurrences. No provider edits. |

Other version changes are listed in the watcher inventory. The collector compares installed public manifests and selected XML against 520. Profile overrides, optional add-on availability and enabled state require runtime verification. A missing entry in one repository is insufficient to deprecate a route.

## Selected skin verification

Run `python3 check.py SIGNED_520.apk PATH_TO_OMEGA_GIT`. The test reads source from the pinned Git objects without executing any Diggz code. Verified XML parsing, selector contracts, conditional visibility, unchanged IDs and order of all eight existing Movies items, exact byte restoration after removing additions, and rejection of drifted input. The two staged output hashes are in the stage receipt. This overlay has no installer, profile writer, version bump or manifest substitutions. It must not be applied to unknown skin versions. Actual enabled state, widget content, lighting, touch and both display layouts remain device gates.

## Movie Portal and TV Portal

All three projections of each Portal item have a path and a matching notification key. The replacement Fold's ExtendedInfo 10.23 manifest had an XML error at line 28. Portal 10.24.57 implements `allmovies` and `alltvshows` at `resources/lib/process.py:314–320`. The staged XML keeps enabled ExtendedInfo first. With legacy disabled and the new Portal and mandatory dependencies enabled, variables select the new paths and corresponding notification keys. Otherwise the original values remain. This cannot supply missing add-ons. Neither Portal nor TMDbM was present on the inspected device. The host test checks both commands in all six projections and exact restoration of the preimages.
