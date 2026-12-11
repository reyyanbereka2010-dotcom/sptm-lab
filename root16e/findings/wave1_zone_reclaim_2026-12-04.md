<!--
[INPUT]: target kernelcache `lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5`
         (build 23E254, iPhone17,5 / t8140 / arm64e); `lab/kc/kext_func_diff.py:_regions`;
         capstone arm64; XNU sources `xnu-12377.121.6/osfmk/kern/kalloc.c`,
         `osfmk/vm/vm_kern.c`, `osfmk/prng/prng_random.c`, `libkern/c++/OSData.cpp`,
         `iokit/Kernel/IOBufferMemoryDescriptor.cpp`; `lab/kc/zone_map.py`.
[OUTPUT]: per-victim allocator determination (typed `kalloc_type` descriptor+size vs
          generic `kalloc`) for IOSurfaceRootUserClient / IOSurfaceClient / IOSurface
          surface object / M2Scaler user client / AGXDeviceUserClient / IOGPUDeviceUserClient /
          IOAcceleratorES / AppleKeyStoreUserClient / AppleJPEGDriverUserClient; the
          verified `kalloc_type` zone-assignment model (boot-random `kmem_shuffle`); the
          per-bucket signature/zone budget; the reclaim matrix and verdict on the
          standing "typed-zone reclaim blocks useful reuse" claim.
[POS]: wave-1 host-only allocator/reclaim study for the kernel-R/W campaign; it tests the
       blocker named in `results/kern_rw_hunt_no_sptm_2026-11-14.md` and
       `results/iosurface_112477_allocator_resolution_2026-11-10.md` and feeds
       `root16e/leads.md`. It adds no device run and no new exploit primitive.
-->

# Wave 1 — typed-zone reclaim: is "type-segregated, reclaim blocked" true? (`23E254`, host-only)

Target: `kernelcache.release.iPhone17,5`, build **`23E254`** (iOS 26.4.1), iPhone17,5 /
t8140 / arm64e. Static only (capstone 5.x, `venv`). All VAs are static
KASLR-slide-relative, tagged `[O]` when read from the named build. No device command was
run. XNU reference tree: `xnu-12377.121.6` (the revision the `23E254` core was built from;
used only to read the *algorithm*, not to attribute bytes).

## 0. Result in one line

The standing blocker is **half true and half false**: classic *generic* sprays (OSData
bytes, `IOMalloc`, mbuf, `ipc_kmsg`, posix shm, pipe buffers) cannot reclaim any of these
victims because they live in **disjoint** `kalloc`/data zones; but the victims do **not**
each own a private typed zone — the `kalloc_type` budget **wraps**, so a victim's typed zone
is shared with ~11–13 other signatures, and that sharing is **re-randomized every boot**
(`kmem_shuffle` seeded by `early_random()`). "Typed-zone reclaim blocks useful reuse" is
therefore **not** a hard block; it is a per-boot probabilistic co-tenancy plus a
deterministic same-class reclaim.

---

## 1. Allocator determination per victim `[O]`

Method: enumerate every `kalloc_type_view` in the `__kalloc_type` sections of all 297 kexts
(the struct at +0x10 = name ptr, +0x20 = signature ptr, +0x28 = flags, +0x2c = size, all
chained fixups decoded as `base + (word & 0xFFFFFFFF)`), then for each victim find the
descriptor's adrp/add xref and disassemble the allocator call. Typed allocations funnel
through the typed wrapper **`0xfffffff00ad18690`** (reads `[desc+0x2c]` as the max size,
then tail-branches to the typed core `0xa6d8d68`); generic allocations funnel through
**`0xfffffff00ad18550`** (passes a hard-coded zone identity `0xfffffff007ce0fe8`, reads no
descriptor).

| Victim object (class) | kext | inst. size | bucket | descriptor VA | alloc site | alloc kind | signature (deterministic) |
|---|---|---|---|---|---|---|---|
| **IOSurfaceRootUserClient** | IOSurface | `0x148` | 368 | `0xfffffff008184d10` | `0xfffffff009efe27c` | **typed** `0xad18690` | `1211111212221212111111111111112111212211` |
| **IOSurfaceClient** (per-surface) | IOSurface | `0x98` | 160 | `0xfffffff008184790` | `0xfffffff009ef2dd4` | **typed** | `1211111281111121112` |
| **IOSurface surface object** (class `IOSurface`) | IOSurface | `0x3c8` | 1024 | *(none)* | `0xfffffff009ee2e00` | **generic** `0xad18550` | — |
| **M2Scaler user client** (`IOSurfaceAcceleratorClient`) | AppleM2ScalerCSCDriver | `0x170` | 368 | `0xfffffff007f2a488` | `0xfffffff008daea98` | **typed** | `1211111212221212111111111112212112112112` |
| M2Scaler `PerfControlClient` | AppleM2ScalerCSCDriver | `0x48` | 80 | `0xfffffff007f2b188` | `0xfffffff008dda904` | **typed** | `1211112…` |
| **AGXDeviceUserClient** | AGXG17P | `0x138` | 368 | `0xfffffff007d59d10` | `0xfffffff0082c2188` | **typed** | `121111121222121211111111111122112112122` |
| AGXAcceleratorG17P (device, not UC) | AGXG17P | `0x1aff0` | **VM** | `0xfffffff007d5ab50` | — | typed, `KT_VM` `0x71` | — |
| **IOGPUDeviceUserClient** | IOGPUFamily | `0x130` | 368 | `0xfffffff008103df0` | `0xfffffff009c0f494` | **typed** | `12111112122212121111111111112211211212` |
| **IOAcceleratorES** | IOGPUFamily | `0x88` | 160 | `0xfffffff008104a70` | `0xfffffff009c37248` | **typed** | `12111112122212121` (**shared by 70 types**) |
| **AppleKeyStoreUserClient** | AppleSEPKeyStore | `0x118` | 288 | `0xfffffff007fa2a98` | `0xfffffff0091bebf0` | **typed** | `12111112122212121111111111112121221` |
| **AppleJPEGDriverUserClient** | AppleJPEGDriver | `0x110` | 288 | `0xfffffff007f00988` | *descriptor present; xref not in `__text`* | **typed** | `1211111212221212111111111111111212` |

Every user client above is `kalloc_type`; the only **generic** object in the list is the
**`IOSurface` surface object** (`0x3c8` → 1024 bucket), whose class alloc tail-calls the
generic wrapper. `[O]` for `IOSurfaceRootUserClient` at `0xfffffff009efe27c`:

```
fffffff009efe27c  adrp x0, #0xfffffff008184000
fffffff009efe280  add  x0, x0, #0xd10        ; x0 = kalloc_type_view (site.IOSurfaceRootUserClient)
fffffff009efe288  mov  w2, #0x148            ; size
fffffff009efe2a4  b    #0xfffffff00ad18690   ; typed allocator
```

The `site.<Class>` naming means the view is a **site-based** `kalloc_type_view` emitted with
the class's `operator new`, not the generic `OSObject` heap.

---

## 2. The zone model, verified against `xnu-12377.121.6` `[O]` (source)

`zone_map.py` was re-checked line-by-line against `osfmk/kern/kalloc.c`:

* `kalloc_type_cmp_fixed` (kalloc.c:1196) sorts by `(size-class idx, strcmp(signature),
  strcmp(name))` — matches `zone_map.prize_views`.
* `kalloc_type_create_iterators_fixed` (kalloc.c:1254) collapses signatures when the
  previous signature is a **prefix** (`strncmp(c_sig,p_sig,strlen(p_sig))==0`) and stores
  `kt_freq_list = unique_sig`, **`kt_freq_list_total = total_sig − unique_sig`**.
* `kalloc_type_distribute_budget` (kalloc.c:1386) and `kalloc_type_apply_policy`
  (kalloc.c:1531, `zbudget_sig = 7·budget/10`, `zbudget_type = budget − that`) — match.
* `kt_fixed_zones` (kalloc.c:463) = `ZSECURITY_CONFIG_KT_BUDGET` = **260** (the value
  `zone_map.py` carries; not re-derived from the binary this pass).

**Refinement the previous passes missed** — `kalloc_type_create_zones_fixed`
(kalloc.c:1778):

```c
if (n_unique_sig > 1) kmem_shuffle(kt_shuffle_buf, n_unique_sig);   // (a)
for (j = 0; j < n_unique_sig; j++) {
    shuffle_idx = kt_shuffle_buf[j];                 // (b) randomised permutation
    zone = kt_zones_for_size[j % n_zones_sig];       // (c) wrap by modulo
    ...
}
```

* `kmem_shuffle` (`vm_kern.c`) draws from `kmem_get_random16`, which lazily seeds from
  **`early_random()`**. `early_random()` (`prng_random.c:267`) is a NIST HMAC-SHA256 DRBG
  seeded from the **bootloader boot entropy + hardware RNG + `ml_get_timebase()` nonce**
  (`early_random_init`, `prng_random.c:202`). It is **different every boot**.
* Consequence: for a bucket with `n_unique_sig` signatures and `n_zones_sig` signature
  zones, the signatures are split into `n_zones_sig` groups of ≈ `n_unique_sig/n_zones_sig`
  signatures, **but which signature joins which group is shuffled per boot**.

Therefore "each type has its own zone" is **false** for any bucket where
`n_unique_sig > n_zones_sig`; the co-tenant set is a per-boot random subset.

### Per-bucket budget for the victim size classes `[O]`

| bucket (size) | unique signatures | signature zones | ≈ co-tenants / zone | total types | victims at this bucket |
|---|---|---|---|---|---|
| 160 | 98 | 9 | 10.9 | 332 | IOSurfaceClient, IOAcceleratorES |
| 288 | 102 | 9 | 11.3 | 161 | AppleKeyStoreUserClient, AppleJPEGDriverUserClient |
| 368 | 154 | 12 | 12.8 | 239 | IOSurfaceRootUserClient, AGXDeviceUserClient, IOGPUDeviceUserClient, IOSurfaceAcceleratorClient |
| 1024 | 60 | 6 | 10.0 | 89 | IOSurface surface object (generic, not in this pool) |

---

## 3. What can and cannot reclaim each victim

Three disjoint reclaim channels exist. "Victim's zone" = `kalloc.type<Z>.<size>`
(`kalloc_type_create_zone_for_size`, kalloc.c:1571).

**(a) Generic spray — BLOCKED for every typed victim.** Plain `kalloc`/`IOMalloc` uses
`kalloc_zone_for_size(KHEAP_DATA_PRIVATE/DATA_SHARED/…)`, named `kalloc.<size>` /
`kalloc.data.<size>`; typed objects live in `kalloc.type<Z>.<size>`. The two families are
separate `zone_t`s created by separate `zone_create` calls. No generic object can land in a
`kalloc.type` zone. So OSData/OSDictionary bytes, `IOBufferMemoryDescriptor` buffers
(`IOMalloc_internal`, IOBufferMemoryDescriptor.cpp:401), mbuf, `ipc_kmsg`, posix shm
*segment* data and pipe buffers **cannot** reclaim any victim in §1 except the generic
`IOSurface` surface object.

**(b) Same-signature / same-class reclaim — AVAILABLE, but layout-preserving.**
* For the big user clients the signature is **unique** (n=1, §1), so same-signature ≈
  same-class. Re-opening the service allocates another instance in the same
  `kalloc.type` zone → deterministic reclaim — but a same-class object has the same layout,
  so this is lifecycle confusion, not a content primitive. This is exactly the outcome the
  earlier passes observed.
* Exception: **`IOAcceleratorES` (`0x88`)** shares its signature `12111112122212121` with
  **70** classes (all `0x88` IOService/IOObject-shaped objects: `IOAcceleratorES`,
  `IOResources`, `IOService`, `IOTextCrypter`, `AppleImage4`, `AppleLockdownMode`,
  `AppleKeyStoreTest`, `IOKDP`, `IOCryptoAccelerator`, …). Any of those 70 reclaims it in
  the shared `sig_zone` (the group is large; `zones_for_type` splits it only partially).

**(c) Cross-signature typed reclaim — AVAILABLE, per-boot probabilistic.** Because
`n_unique_sig > n_zones_sig` (§2), each victim's `kalloc.type` zone holds ≈ 10–13
signatures chosen at random per boot. A UAF on the victim can be reclaimed by a *different*
typed object in the same bucket on a favourable boot. App-reachable classes that sit in the
victim buckets (candidate co-tenants) `[O]`:

* bucket 368: `IOSurfaceAcceleratorClient 0x170`, `AGXDeviceUserClient 0x138`,
  `IOGPUDeviceUserClient 0x130`, `IOTimeSyncSyncUserClient 0x140`,
  `IOTimeSyncDaemonUserClient 0x138`, `IOTimeSyncClockManagerUserClient 0x138`,
  `IOAccessoryIDBusProxyPD 0x130`, `IOSCSITargetDevice 0x130`, `AppleUSBXHCIDevice 0x170`,
  `IOBlockStorageDriver 0x158`, `AppleEmbeddedButtonController 0x138`,
  `AppleT8030SOCTuner 0x128`, `AppleDialogSPMIPMURTC 0x148`.
* bucket 288: `AggressorUserClient 0x120`, `AppleSPUBattChannelUserClient 0x118`,
  `AppleSPUDispADCUserClient 0x118`, `IOUserBlockStorageDevice 0x118`,
  `AppleHIDKeyboardEventDriver 0x118`, `AppleMultitouchHIDEventDriver 0x110`,
  `AppleUserHIDEventService 0x110`, `IOHIDEventDriver 0x108`, `struct necp_fd_data`,
  `struct tmpfs_node`.
* bucket 160: `M2ScalerScalingControl 0x90`, `AGXAllocationList2 0x98`,
  `AppleHIDKeyboardEventDriver`-class neighbors, `struct pf_src_node`,
  `struct nstat_extended_sock_locus` (these are typed `site.struct` views, not libkern).

A reclaim is only *useful* if the chosen co-tenant can be allocated on demand **and** a
caller-controlled 8 bytes land at the offset the victim consumes. That offset mapping is the
remaining per-object step (see §5).

---

## 4. Objects an app can shape with content, and their zones `[O]`

| Shaped object (app source) | kernel allocator | zone family | size classes |
|---|---|---|---|
| `OSData`/`OSDictionary`/`OSArray`/`OSString`/`OSNumber` *buffer* | `kalloc_ext(KHEAP_DATA_PRIVATE,…)` (OSData.cpp:92) | **generic data** | any `kalloc.<size>` |
| same *object header* | libkern default (`OSMetaClass` alloc) | **generic** | ≤ 0x180 |
| `IOBufferMemoryDescriptor` buffer | `IOMalloc_internal` (IOBMD.cpp:401) | **generic** | any |
| mach message body | dedicated `ipc.kmsg` zone | **dedicated** | ≤ 16 KiB |
| socket / mbuf data | dedicated `mbuf` zones | **dedicated** | mbuf classes |
| posix shm *segment* data | `kalloc` generic | **generic** | any |
| pipe buffer | `kalloc` generic | **generic** | page multiples |
| **IOSurface surface object** | generic `kalloc` (`0xad18550`) | **generic** | 1024 (`0x3c8`) |
| `IOMemoryDescriptor` | typed view `0x60` | **typed** | bucket 96 |
| `IOMultiMemoryDescriptor` | typed `0x70` | **typed** | 80 |
| `IODataQueue` | typed `0x20` | **typed** | 32 |
| `OSBoolean` / `OSSerialize` / `OSSerializer` | typed `0x10` / `0x50` / `0x28` | **typed** | 16 / 64 / 32 |
| `pshm_info_t` / `pshmnode_t` / `pshm_mobj_t` | typed `0x70` / `0x10` / `0x18` (data views) | **typed** | 80 / 16 / 32 |
| `struct tmpfs_node` / `struct necp_fd_data` / `struct pf_src_node` | typed `site.struct` views | **typed** | 288 / 288 / 160 |

Key takeaway: the *bulk-byte* spray objects are all **generic or dedicated** and therefore
cannot touch a `kalloc.type` zone. The only app-shapeable **typed** objects are small
(≤ 0x70) and lie in buckets 16–96, **none of which match a user-client victim bucket**
(160/288/368). So the only typed co-tenants a sandboxed app can place near a victim are
**other user clients / IOService objects** opened on the same service surface.

---

## 5. Matrix (victim → zone → reclaimable → candidate)

| Victim | Zone type | Bucket | Generic-spray reclaim | Same-type reclaim | Cross-type typed reclaim | Candidate spray (controlled 8 B at victim offset) |
|---|---|---|---|---|---|---|
| IOSurfaceRootUserClient `0x148` | typed, unique sig | 368 | **no** | yes (layout-preserved) | yes, boot-random (~13/154) | the 368-pool user clients in §3c; victim offset `+0xd8` (112477 stale lock ptr) — needs a co-tenant that stores a caller u64 at `+0xd8` |
| AGXDeviceUserClient `0x138` | typed, unique sig | 368 | **no** | yes | yes, boot-random | IOGPUDeviceUserClient / IOTimeSync*UC (same pool); offset TBD |
| IOGPUDeviceUserClient `0x130` | typed, unique sig | 368 | **no** | yes | yes, boot-random | AGXDeviceUserClient / IOTimeSync*UC; offset TBD |
| M2Scaler UC (`IOSurfaceAcceleratorClient 0x170`) | typed, unique sig | 368 | **no** | yes | yes, boot-random | IOSurfaceRootUserClient / AGX / IOGPU UC; offset TBD |
| AppleKeyStoreUserClient `0x118` | typed, unique sig | 288 | **no** | yes | yes, boot-random | AggressorUC / AppleSPU*UC / HID event drivers; offset TBD |
| AppleJPEGDriverUserClient `0x110` | typed, unique sig | 288 | **no** | yes | yes, boot-random | same 288 pool; offset TBD |
| IOSurfaceClient `0x98` | typed, unique sig | 160 | **no** | yes | yes, boot-random | 160 pool (M2ScalerScalingControl, typed structs) |
| IOAcceleratorES `0x88` | typed, **shared sig (70 types)** | 160 | **no** | yes | **yes, deterministic** (same sig group) | any of the 70 same-signature `0x88` IOService/IOObject objects |
| IOSurface **surface object** `0x3c8` | **generic** | 1024 | **yes** | n/a | n/a | OSData/mbuf/`IOMalloc` at ~0x400–0x800, or a new IOSurface instance |
| AGXAcceleratorG17P (device) `0x1aff0` | typed, `KT_VM` | VM | no | yes | n/a (VM zone) | not a user-client target |

---

## 6. Verdict on the standing blocker

1. **"Freed object is type-segregated; typed-zone reclaim blocks useful reuse"** — for
   *generic* sprays this is **correct and now proven** at the zone-family level
   (`kalloc.type*` vs `kalloc*`), and it is the reason OSData/mbuf/kmsg/shm/IOMalloc sprays
   failed.
2. **But it is not an absolute block on useful reuse.** `kalloc_type` zones are **not
   one-per-type**: at every victim bucket `n_unique_sig ≫ n_zones_sig`, so a victim's
   typed zone is shared with ≈ 10–13 other signatures, and (per `kalloc_type_create_zones_fixed`
   + `kmem_shuffle` + `early_random`) **which** signatures share it is re-randomized every
   boot. Two app-reachable user clients can thus co-tenant; a UAF on one is reclaimable by
   the other on a favourable boot. `IOAcceleratorES` is reclaimable **deterministically**
   by 70 same-signature classes.
3. **Reachable candidates exist**, and the only missing link to a content primitive is the
   per-object field map: find a co-tenant user client whose external method writes a
   caller-controlled 8 bytes at the victim's consumed offset (e.g. `+0xd8` for the 112477
   IOSurface UAF, offset `+?` for each AGX/IOGPU/AKS/JPEG victim). That offset map is the
   concrete next step and is **not** done here.
4. The earlier passes were correct that no *controlled replacement was observed*; they were
   **incomplete** in concluding the allocator forbids one. It does not forbid it; it makes
   it probabilistic and class-pair-specific.

No kernel read/write is claimed. Standing gate unchanged: `kread backend: NONE`,
`kwrite backend: NONE`, `target proof: CLOSED`.

## 7. Reproduction (host-only)

```sh
cd /path/to/sptm-lab && source venv/bin/activate
KC=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
# descriptors (7854) + buckets + zone budget:
python3 lab/kc/zone_map.py "$KC" 0x148
# victim descriptor -> alloc site (adrp/add xref) + allocator kind:
#   typed wrapper 0xfffffff00ad18690 ; generic wrapper 0xfffffff00ad18550
python3 - <<'PY'
import sys; sys.path.insert(0,'lab/kc')
import kext_func_diff as KF, capstone
data=open('lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5','rb').read()
regs=KF._regions(data)   # 3173 regions; 297 kexts
print([r[:1]+r[3:5] for r in regs if r[4]=='__kalloc_type'][:3])
PY
# model verification: xnu-12377.121.6 kalloc.c:1196,1254,1386,1531,1578,1778; vm_kern.c kmem_shuffle
```

Unresolved build-specific inputs: `kt_fixed_zones` value assumed 260 (not re-read from
`23E254`); `AppleJPEGDriverUserClient` allocator xref not located in `__text` (descriptor
present → typed); the exact per-boot shuffle seed is unobtainable statically (it is
`early_random()`).
