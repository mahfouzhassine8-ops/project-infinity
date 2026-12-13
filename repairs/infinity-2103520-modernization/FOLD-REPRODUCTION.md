# Infinity 2103520 · live relaunch failure and Python worker overlap

December 12, 2026. The two observations below come from different sessions. The installed APK matched the [authenticated 520 input](stage-receipt.json). Both acceptance failures remain open. No device logs, profiles or screenshots are included here.

## Ordinary Close and relaunch on the replacement Fold

The active Home screen showed add-on cards and Continue Watching alongside an empty Movies Latest Releases feed. Python calls were still completing. Three actions observed before Close progressed through GIL acquisition and bytecode execution, with no correlated persistence wait in that sample.

* Using the ordinary **Close Kodi** control produced **CHECKPOINT_FAILED** after 369 ms. The only fatal entry was `compat: exactly_one_hash_verified_compat_resident_required`. Native writer count was zero at the sample. Admission had been sealed. Durability and safe termination were both false. A zero active count does not establish durable writes.
* The system launcher came back. An ordinary launcher open and selection of Infinity created a new chooser process while the **same Kodi engine PID** remained alive. The app displayed **Infinity save checkpoint failed**. Observation stopped at that dialog. No Force Close, kill, setting change, reinstall or data reset. This establishes a blocked relaunch after failed Close. It did not reproduce a fresh engine launching with all Python functions unavailable.
* The installed Compatibility Service was disabled with reason NONE, an empty origin and no recorded use or update, in the installation cohort of Command Center. The bundled files were present, with no observed external override. None of the 27 observed writer entries identified this service. The writer list alone cannot enumerate all Python threads. The checkpoint specifically requires exactly one live, verified participant.

The 520 source at `xbmc/interfaces/generic/ScriptInvocationManager.cpp:462–467` closes admission. At `xbmc/platform/android/activity/InfinityAndroidCheckpoint.cpp:1196,1226–1227` the coordinator checks the verified resident count. The manager counts unfinished entries with a reverified matching contract at lines 664–674. This protection must stay in force. The [registration correction](REGISTRATION.md) targets availability before services start, without changing admission, hash checks or deadlines. Its effect on the live checkpoint still needs verification.

## Earlier retained Fold trace

The older filtered trace lacked a process identifier. The times in this table are relative to request 74's first recorded dispatch lock in that trace. They use the native monotonic clock. No PID is borrowed from the live session.

| Relative time | Evidence |
|---|---|
| −16.2 s | Invoker 69 previously logged execution finished on its original worker. |
| 0 µs | Request 74 has an already assigned invoker, 69, at the first dispatch lock. |
| +3 to +14 µs | Another thread's request 75 takes the lookup lock and reaches dispatch with an unassigned invoker. |
| +21 to +43 µs | Request 74 sees 69 again, then reports a **fresh** dispatch as 70. |
| +254 µs | Worker 70 enters GIL **restore** without a new interpreter creation. A fresh uninitialized Python invoker would take the creation branch. |
| +20.512 ms onward | Seven workers log interpreter creation without matching returns. The restore on 70 does complete. Worker 70 reports an execution error indicator, which alone does not establish a crash. |
| Next 54.8 s | Eight further workers reach GIL wait without recorded acquisition. No matched sampled owner and waiting-thread pair establishes a persistence deadlock. |

In 520, `xbmc/interfaces/generic/ScriptInvocationManager.cpp:835–885,914–915,937–1010` separates handle lookup, invoker lookup and final dispatch. Lookup resets a parked invoker prematurely. A concurrent request can then evict that owner while the original caller still holds its invoker. Dispatch can wrap the same initialized invoker in a different worker. The original thread can still finalize it through `LanguageInvokerThread.cpp:169` and `../python/PythonInvoker.cpp:903,1012`. At `PythonInvoker.cpp:265–338`, a pre-existing thread state selects restore instead of interpreter creation.

The observation is consistent with a real ownership error reproduced below. It does **not** identify the ultimate instruction holding the GIL. The later GIL-wait milestones follow initialization bookkeeping that also needs the ledger mutex (`InfinityScriptPersistence.h:176`, `PythonInvoker.cpp:291–292`). That weakens the hypothesis of an uninterrupted hold of that mutex across the whole interval. Shorter waits or different locks remain possible.

## Reproduction and correction

[Native patch](native/selected.patch) · [controlled dispatcher](native/dispatch.cpp.in) · [host runner](native/dispatch.py)

The host test forces the observed lookup and dispatch order. It uses 520 manager and worker source, the real CPython 3.11.7 interpreter, persistence code and POSIX critical sections. Kodi services, scheduling and user content are represented by controlled substitutes. It detects a second owner before permitting unsafe interpreter use. It does not deliberately corrupt Python or force a GIL deadlock.

| Check | Signed source | Staged source |
|---|---|---|
| Request 74 worker | 70 | 69 |
| Duplicate ownership | 1 | 0 |
| Second retrieval of same handle | 10 | −1 |
| Calls in the exercised scenario | 2, stopped at unsafe transfer | 23, including overlap, retirement and refusal cases |
| Interpreters created / retired | 2 / 2 | 19 / 19 |
| Reported event loss / sampled slow waits | 0 / 0 | 0 / 0 |

The changed path takes a reusable handle only once. It defers Reset until the same parked worker is confirmed under the worker lock. A displaced lookup takes a clean invoker. An evicted worker finishes admitted work before retirement. The manager does not hold the worker lock through Python execution. Admission, quarantine and protected writes remain checked. Python scheduling policy, interpreter and GIL code are unchanged.

The unavailable Home feed, the failed Close and the handoff are independently actionable. No single one yet explains every owner-reported Empty Shell incident. No change here authorizes a new installation, baseline promotion or a claim of device acceptance.

## Comparison with the responsive startup

The retained filtered USB capture from the replacement Fold had 69 fresh dispatches, 69 interpreter starts, 69 returns, no reported trace overflow, and no previously assigned invoker sent to a fresh worker. Only 40 workers reported execution finished in that interval. Long-running services need not finish during startup. The [comparison](check_handoff_trace.py) matches the separate incident's relative dispatch pattern in a controlled fixture. It rejects a normal parked restart, a new interpreter, incomplete prior execution, trace loss and mismatched process or caller. The historical source lacks a PID, so this comparison does not assign either the PID or the contents of the USB capture to that incident.

[ARM64 verification and remaining application checks](REPORT.md#native-integration) · [Exact file-level comparison](linked-stage.json)
