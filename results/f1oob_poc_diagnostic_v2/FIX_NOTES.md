# F1OOB diagnostic revision

This separate revision preserves surface creation and the AGX type-0x82 span measurement. It removes victim allocations, Metal shader compilation, the cross-object write/read dispatches, and the fixed `+0x20000` GPU access. The fixed-offset path was outside the 64 KiB Metal buffer and could issue an out-of-bounds GPU access.

The runtime report now compares the IOSurface allocation with the AGX span. For the recorded iPhone14,6 / 24A446 run, both are `0x10000`; this does not provide a cross-object interval or establish kernel read/write. The source package was not built or run during this edit. The original archive and source remain unchanged.
