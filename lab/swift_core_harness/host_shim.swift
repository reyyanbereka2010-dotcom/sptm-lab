// host_shim.swift — macOS-host-only stand-in for os_proc_available_memory().
//
// The on-device pressure loop in JBApp/ExploitCore.swift calls
// os_proc_available_memory(), which the macOS SDK marks API_UNAVAILABLE(macos),
// so the parity harness cannot typecheck the file on a Mac. This shim is
// compiled ONLY by lab/test_swift_core_parity.py, never into the app.
//
// Returning 0 means "unknown", which ExploitCore's floor check already treats
// as "keep climbing" (`avail > 0 && avail < floor`). The harness never runs
// the device pressure path, so the value does not affect any vector.

func os_proc_available_memory() -> Int {
    return 0
}
