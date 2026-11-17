# Ghidra delta write recheck — 24A446

Target: iPhone14,6 / A15 / iOS 27.0.1 / build 24A446.

## Strongest static lead: AppleFirmwareKit selector 1

Ghidra decompilation of `0xfffffff0088db490` shows:

```c
count = *(uint32_t *)(args + 0x18);
src = *(uint64_t *)(args + 0x10);
for (i = 0; i < count; i++)
    *(uint64_t *)(client + 0x108 + i * 8) = *(uint64_t *)(src + i * 8);
```

The AFK shared-memory client allocation path uses a `0xf0` object size and
initializes fields only through approximately `+0xe0`. This is a real static
counted heap overwrite shape if the user client can be opened and selector 1
reached.

## Reachability result

The device registry census found no `AFKSharedMemoryRegion`,
`AFKSharedMemoryUserClient`, or equivalent `afksharedmemory` service. The
existing selector sweep therefore made zero calls. No crash, corrupted object,
kernel read/write, credential mutation, or uid-0 transition was observed.

## Other fresh delta candidates

- The AppleFSCompression indexed stores are decompressor output copies. Ghidra
  shows explicit remaining-output checks and bounded copy loops; the destination
  is the supplied decompressor output buffer, not an arbitrary kernel address.
- The APFS indexed stores use an internal byte-sized/table index or fixed
  offsets after size checks.
- The broader guard-to-indexed-store hits in core-kernel and hardware kexts are
  internal bitmaps, fixed fields, or functions with no live 24A caller/fixup
  path from the app. Hardware-only candidates remain outside the app’s openable
  surface.

## Verdict

The AFK selector is the only new static write-shaped candidate worth retaining,
but it is not an app-reachable primitive on the attached A15. No usable kernel
write primitive or uid-0 transition was demonstrated.
