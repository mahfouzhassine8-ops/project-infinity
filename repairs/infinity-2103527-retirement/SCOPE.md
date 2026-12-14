# Preserve verified close evidence after interpreter receipt consumption

The signed 527 QA install succeeded. The independent Android closed-handle test failed after both FileIO closes were recognized. CScriptInvocationManager::OnExecutionDone takes the per-invocation completion receipt before the database barrier. The original test harness left that receipt in the ledger. Performing the same take reproduces the two resource blockers.

Only the successful Retired path in InfinityScriptPersistence.h and the eligible key in InfinityProtectedWrites.h may change. Retain successful retirement on the matching lock transaction without consuming, delaying or recreating the one-shot manager receipt. All admission, child, file descriptor, inode, writer, error, database and sealing requirements still apply. No other application code changes, data mutation, provider edits, shutdown deadline changes or forced exits.

Use 527 for exact source and runtime comparisons. Verify the consumed and unconsumed paths, failed retirement, reused IDs, pending writes, incomplete identity checks, duplicate FDs and all earlier close cases in isolation. Check the ARM64 ABI, ownership, original signing and Android 17 update independently. Retest normal Exit and retained-duplicate refusal in separate disposable Android runs. Never infer Fold acceptance from this evidence.
