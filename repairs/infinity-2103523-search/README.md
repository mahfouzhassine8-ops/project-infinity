# Infinity 523 · Search additions

This is a staged source correction for the installed QA, whose SHA-256 is `1d2b8aa11c98ccbfacdac57d62e3c22569b6739c19d4df92f61ffb283f686023`. The APK and installed profile are unchanged. No signing, installation, release or Fold acceptance is claimed.

## What changed

The staged files are under `assets/addons/script.infinity.commandcenter/`.

| File | SHA-256 on 523 | Staged SHA-256 |
|---|---|---|
| NAVIGATION-CONTRACTS.json | fd5b58e3a8a5671ded84c0a91ba57d1bbd03a51c5d08869805d33269d275d76d | ac7186be9f87d389a036aca39b1d8dd6b1136d1ca24415480362c935a757fc19 |
| infinity_search.py | a5949485c723cd56f727feec40f3be66eb60976af255ede431040511c145dc44 | 21ecf8a232dfbd280819967da1b795ab214c93101e8574f84e4a096f03d8c5a8 |

The registry keeps all seven existing contracts and appends three reviewed variants. The existing inventory checks source files, enablement and manifest identity and rechecks the selected source bytes before dispatch. These variants grant Search only. There is no change to saved navigation, identity lookup, Watchlist, Trakt, playback, provider code, native code, settings or UI. Asgard was absent from the Fold inventory and is excluded.

| Add-on | Why 523 excluded the published files | Reviewed request |
|---|---|---|
| Otaku 5.3.6 | Seven of eight checked files no longer matched 5.3.4. | Movies, TV and Anime pass escaped path segments through resources/lib/Main.py lines 1020–1042 and 1121–1151 to the browser. |
| WatchNixtoons2 0.14.25 | Two of eight files no longer matched 0.14.24. | lib/plugin.py lines 511–546 and 1778–1784 dispatch movies and series to the catalog. |
| Absolution 4.4.2 | No reviewed contract for absolution.py. | resources/lib/modules/router.py lines 221–231 and 289–299 dispatch movieSearchterm or tvSearchterm with the name parameter. |

Absolution's own search_term assumes its category table already exists. Both direct queries failed on an empty in-memory SQLite fixture. The menu creates the required table at movies.py lines 200–214 or tvshows.py lines 184–198. The new contract requests this preparation using the normal native directory lease before the first query per category, profile and source set in the Home session. It limits the response to one item without metadata, discards the menu and never displays or caches it. The add-on retains its normal internal search-history behavior. Infinity does not read or write the provider database. Setup adds one directory request on first use and must still be timed on Android.

## Selected verification

* Passed on CPython 3.11.7 against the signed APK. Tested the actual Search inventory and router with a simulated enabled Kodi inventory and simulated directory replies. Both Movies and TV Search All, individual selection, query encoding, attribution and single dispatch passed. The earlier Otaku and WatchNixtoons2 releases remain eligible. Absent, disabled and changed sources fail safely. Cancellation, failure, busy, profile change and disablement during setup prevent query submission. No setup rows entered the results or cache.
* Passed on CPython 3.12.14 with the hash-checked provider handler functions. Otaku received the expected movie, TV and anime formats. WatchNixtoons2 received the expected movie and series queries. Absolution's first-use and subsequent terms reached the listing request for both categories using in-memory SQLite. Query text included Unicode, spaces and reserved URL characters. Network, account, settings and final provider responses were isolated. This does not verify real results or the Fold's installed source bytes.
* XML, code and metadata of the original APK were only read. No provider or third-party archive is included. Source commits, filenames, release hashes and 3.11.7 structure digests are recorded in sources.json.

## Reproduction

Use a clean directory with GitHub raw file access, curl, patch and Python. APK is the signed 523 path. Use Python 3.11.7 for the structural check and a Python with SQLite for the handler check.

```sh
python3 -B fixtures.py "$APK" ./provider-inputs
python3.11 -B test_search.py "$APK" ./provider-inputs
python3.12 -B test_handlers.py "$APK" ./provider-inputs
python3 -B stage.py "$APK" ./staged-cc
```

The next checks are matching the installed files to these inputs and completing the pending live Movies Search observation. The two source files belong to the signed Command Center manifest. Packaging must refresh the authenticated module manifest, signature and install metadata using the established signing process, preserve all unrelated members, and verify install-over. Copying these files into the installed profile would violate module integrity.
