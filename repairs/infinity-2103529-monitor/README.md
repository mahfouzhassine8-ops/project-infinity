# Diggz Account Manager and Infinity 529 Exit

## What to keep

The installed Diggz Account Manager 1.4.5.54 handles account settings and renewals. Its service lock limits the number of background instances. The settings lock serializes both reads and writes. Neither lock by itself tells us whether an account update is complete. The correction leaves both locks and every save check intact.

## What failed

The Fold recorded a failed Exit after 25.103 seconds on December 13. The outstanding service lock and closed settings lock both belonged to the same still-registered writer, 22. Its last log line placed it at the start of its renewal loop. The Fold did not log the monitor's invocation ID. The source and host reproduction establish a concrete missed stop signal that matches this failure pattern. Physical confirmation remains pending.

The installed add-on code explains the sequence. These references point to source files, with no account contents collected.

* The background entry point in service.py calls entry.py lines 34–41. It keeps embedded-service.lock around runpy.run_path with run_name='__main__'. The lock closes in runtime/embedded.py lines 47–71 when this scope returns.
* runtime/embedded.py lines 102–127 serialize settings operations separately. Depending on the component, they use the Kodi settings API or a temporary file, flush, fsync when available, and replace. The service and settings files serve different purposes.
* main/lib/reauthorize/modules/control.py line 20 creates xbmc.Monitor inside the nested execution. main/lib/startup.py lines 170–206 and 903–905 check for abort during the renewal loop. The five-minute poll interval includes abortible waits of at most one second each when idle.
* In the signed 529 native source, xbmc/interfaces/python/PythonInvoker.cpp line 1200 sets __xbmcinvokerid__ in the original main module. CPython 3.11.7 Lib/runpy.py lines 26–49 and 91–104 temporarily replace that module. xbmc/interfaces/python/LanguageHook.cpp lines 160–179 return -1 when that ID is absent. xbmc/interfaces/legacy/Monitor.cpp lines 22–30 store the result at registration.
* xbmc/interfaces/generic/ScriptInvocationManager.cpp lines 490–531 request a cooperative stop. xbmc/interfaces/python/XBPython.cpp lines 310–323 and 625–646 match by ID on registration and on notification. The original ID 22 cannot match -1. This can leave the service inside a perfectly ordinary background wait through the checkpoint deadline.

## Source candidate

In xbmc/interfaces/python, LanguageHook.h holds a native invocation ID defaulting to -1. PythonInvoker.cpp sets it before publishing the interpreter hook. XBPython.cpp consults that retained hook only for a missing monitor ID in the two Android checkpoint paths. A known ID still wins. A foreign, unbound or absent hook provides no new authority. The monitor holds a reference to its language hook until destruction. No Python lookup, new lock or unbounded work is added to the notification loop.

Diggz can now participate in the existing cooperative stop protocol. Actual writes, descriptor closure, retirement and SQLite checks remain independently mandatory. No timeout extension, automatic unlock, force-stop, lock exemption, account migration or add-on modification is part of this change. All 9,416 other native files compare identically to 529. No APK was assembled or installed.

## Focused host verification

| Selected case | Signed-source 529 | Source candidate |
|---|---|---|
| Monitor registered before notification in nested startup | Stop missed, two blockers | Stop received, zero blockers and sealed |
| Monitor registered after request in nested startup | Stop missed, two blockers | Latched stop received, zero blockers and sealed |
| Direct startup | Clean | Clean |
| Duplicate file handle | Previous tests retained | Blocked until duplicate closed |
| Tracked dirty buffer | Previous tests retained | Blocked |
| Pending SQLite transaction | Previous tests retained | Blocked |

The harness uses the retained CPython 3.11.7 subinterpreter, production persistence observer and database barrier, actual Kodi monitor and event sources, and extracted production lookup and dispatch methods. It models the service entry and its registration under runpy, with a separate shutdown thread for the early case. Test doubles supply the Kodi application, invocation assignment, logging, GUI and service broker. Synthetic profile markers were compared byte-for-byte. Other interpreter and unbound monitors stayed unsignaled. Ordinary abort behavior remained unchanged. This does not test a live authorization or renewal.

## Reproduction

Use the original 529 native source map and a disposable copy of its exact tree. Run stage.py with the copy, the signed-source map and a new output map outside the tree. Check the inputs.json hashes before use. For check.py use the retained host environment from the 527 retirement checks with PY, LAB and PREV pointing to the 3.11.7 build, native extension fixtures and reviewed host objects. Supply the unpatched or patched source directory and an empty scratch output directory as its two arguments. The fixture never uses a device profile.

## Remaining Android gate

This is a host-verified candidate. It needs a linked ARM64 engine, ABI comparison and an Android checkpoint run with nested startup, an independent retained-duplicate refusal and a clean same-profile relaunch. The separate signed 529 Android 17 closed-lock run 49210812114 retained four records after script completion. Four descriptor permission failures occurred in a separate sample before Exit. That sample does not prove why the final inventory failed. Capture the inventory outcome during the checkpoint before changing any file-handle verification. Do not waive incomplete proof. No sign-off on Fold shutdown or promotion is implied.
