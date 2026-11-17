# AppleFirmwareKit selector-1 counted copy: static OOB, live service absent

Target: iPhone14,6 / A15 / iOS 27.0.1 / 24A446.

## Static result

`lab/kc/handler_scan.py results/kctriage_all_24A446.json --kext com.apple.driver.AppleFirmwareKit --min-idx 1 --show-args` identifies the first 2022 dispatch table at `0xfffffff007db0270`, selector 1, handler `0xfffffff0088db490`.

The handler reads `structureInputSize` from `IOExternalMethodArguments+0x18`, treats it as a count of 8-byte entries, validates the source range, then performs:

```asm
ldr x17, [x17]
str x17, [x0+0x108, x12, lsl #3]
```

The AFK shared-memory user-client allocation path at `0xfffffff0088d77f0` passes `0xf0` as the class allocation size; its constructor initializes fields through `+0xe0`. Therefore selector 1's first store is beyond the declared object allocation (`+0x108`), and a nonzero caller-controlled count supplies an 8-byte-stride heap overwrite shape.

## Live reachability

The helper ran:

```text
selsweep svc=afksharedmemory pats=8 secs=15
  afksharedmemory: not present
selsweep svc=AFKSharedMemoryRegion pats=8 secs=15
  AFKSharedMemoryRegion: not present
selsweep svc=afk_mem_uc pats=8 secs=15
  afk_mem_uc: not present
ioscensus
  scanned 1075 IOService instances
  openable (class,type) pairs: 32
```

No AFK service or AFK user client appeared in the registry walk. The candidate is consequently static-only on this A15 target; no selector call, crash, kernel write, credential mutation, or uid transition was observed.

Final helper identity stayed `uid=501 euid=501 gid=501`.
