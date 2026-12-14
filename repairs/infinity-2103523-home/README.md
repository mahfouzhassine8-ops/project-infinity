# Infinity 523 · Home and Search verification

**Source candidate only.** The Windows connection was offline during this work. The installed app remains QA 2103523. No new package was signed or installed. The results below are host measurements with private synthetic inputs. Physical startup and provider availability remain open.

## Home responsiveness

On the previous Fold run, the controls appeared by eight seconds, the add-on row by 24 seconds and Latest Releases by 36 seconds after selecting Infinity. In that run the Latest Releases interpreter began around 21.3 seconds and the worker ran for about 14 seconds. The native trace does not timestamp when that particular feed first became eligible. The time spent waiting for readiness, waiting in the job queue and retrieving provider data remains to be separated. No readiness condition, queue priority or startup schedule has been changed.

The signed Command Center plugin.py line 652 asks Resume Hub for exact progress on every card. In resume_hub.py lines 733–744 this scans the complete items and watched maps and recomputes identity groups. With 20 visible typed cards and 700 stored rows, grouping handles 20 × 701 inputs. This cost is present even before network fetch or artwork timing is considered.

The Home candidate uses the same identity and grouping functions to identify the complete group for each proven duplicate of a saved identity. Adding that same identity to its group cannot connect it to more records. The original exact_progress function still determines the final position, completion and suppression. Ambiguous, conflicting, untyped and unmatched cases use the full snapshot. Only a Home movie or TV Continue row is eligible. The temporary views are local to the one render, bounded by the existing bucket limits and never written. All paths and context actions still use the complete snapshot.

### Measurements

Host CPython 3.11.7, five measured renders per sample after warm-up, shown as medians. Includes the original listing, projection, preparation and card construction, with stand-ins for Kodi, profile loading and display. No streaming, actual artwork fetch or TV playback was timed.

| Visible cards | Stored rows | Movies before → candidate | TV before → candidate | Identity inputs before → candidate |
|---:|---:|---:|---:|---:|
| 1 | 1 | 0.22 → 0.23 ms | 0.40 → 0.42 ms | 2 → 2 |
| 20 | 46 | 11.50 → 6.39 ms | 51.00 → 14.48 ms | 940 → 86 |
| 20 | 320 | 56.25 → 9.80 ms | 152.32 → 25.38 ms | 6,420 → 360 |
| 20 | 700 | 136.84 → 24.87 ms | 506.51 → 46.42 ms | 14,020 → 740 |

The row counts describe the exact-progress grouping pass only. The candidate processed 94.7% fewer grouping inputs on the largest fixture. This result cannot be extrapolated to a percentage improvement in whole-app startup.

82 comparisons matched including complete returned card fields, actions, path, selection, order, offsets and input snapshot. Tests included a one-card view, empty lists, older entries, episode conflicts, cross-episode separation, hidden rows, watched replays, conflicting identifier chains, previously failed destinations, position changes between renders and out-of-limit fallback. The 82 comparisons do not establish successful playback of an owner's saved destination.

## Search

The earlier c08d2d17 work keeps the seven existing provider contracts and adds Search-only checks for Otaku 5.3.6, WatchNixtoons2 0.14.25 and Absolution 4.4.2. Asgard was absent and is excluded. With just these three pinned source sets in a mock Kodi inventory, 523 rejected all three and the staged registry recognized all three. The median fresh scan increased from 9.811 to 16.596 ms, and repeat validation from 0.999 to 2.614 ms over seven samples. The extra checks have a real cost. This test does not measure internet response time or the full installed inventory. The prior scoped tests cover actual handler functions with external calls isolated.

## Combined source and remaining work

The base APK hash, original module signature and 81 signed module files were verified. The staged source differs in exactly three files under assets/addons/script.infinity.commandcenter. The original Resume Hub, native engine, providers, skin, Cast and Cobra were not edited. No account, settings, saved playback data or phone files were accessed during this offline check. Shutdown is deferred.

| File | Scope |
|---|---|
| plugin.py | Reuse Home display identity work for the current list only |
| NAVIGATION-CONTRACTS.json | Append the three reviewed Search variants |
| infinity_search.py | First-use provider setup for the selected Absolution interface |

The next phone checks are the installed provider source hashes, retained Home timestamps from the same engine session and live Movies Search. The three Search handlers need live results on a subsequent signed build. The source receipt is separate from APK member verification. Packaging requires original signing of refreshed module metadata, install-over and preservation gates. Do not copy staged files into a profile.

## Reproduce from the repair directories

Use the authenticated 523 APK with CPython 3.11.7, OpenSSL, patch and the paired infinity-2103523-search directory. The archive includes the public verification key under its repository path. Fixture paths and release hashes are specified in that Search directory.

```sh
cd repairs/infinity-2103523-home
python3.11 -B compare.py "$APK"
python3.11 -B profile_search.py "$APK" "$PROVIDER_INPUTS"
python3.11 -B combined.py "$APK" ./new-source-staging
```
