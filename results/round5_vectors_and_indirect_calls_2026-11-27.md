# Round 5 — vector regeneration and kext→kernel call resolution

<!--
[INPUT]: the lost decmpfs vector set; chained-fixup-free kernelcache slot encoding
         measured from __DATA_CONST,__auth_got; openable kext __TEXT_EXEC,
         __auth_stubs; sym_union_24A446.json for target names.
[OUTPUT]: lab/decmpfs_sweep.py (vector generator, self-checking),
          results/decmpfs_vectors_regen/* (3 vectors),
          lab/kc/indirect_calls.py (stub + GOT resolution), and the first
          measurement over the 12 app-openable kexts (23,021 call sites,
          437 distinct kernel targets, 138 named).
[POS]: turns "kext→kernel calls are invisible" into a working instrument, and
       restores the measurement loop's input data. Device confirmation is
       blocked on an on-device trust prompt.
-->

Date: 2026-11-27
Target: `iPhone14,6`, iOS 27.0.1 `24A446`

## 1. The vectors are back, and they self-check

The original generator was lost and every surviving `decmpfs.hex` was a 16-byte
resource-fork header (`fpmc`, type 4, size 131072) with no payload, so the set
could not be restored from the repo. `lab/decmpfs_sweep.py` rebuilds it:

```text
chunked-produce0-one     codec=chunked plain=131072 xattr=16B rfork=131152B selfcheck=PASS
chunked-valid            codec=chunked plain=131072 xattr=16B rfork=131152B selfcheck=PASS
inline-valid             codec=inline  plain=8192   xattr=8219B rfork=0B     selfcheck=PASS
```

`selfcheck` decompresses the artifact with the script's own parser before
writing it, so the plaintext is proven before the kernel sees it. The chunked
form is type 3 (zlib chunks + chunk table + `fpmc` footer) rebuilt from the
header layout that survived; the original type 4 (LZVN) payload is not
reconstructible because no encoder for it exists here.

**Device note:** the on-device copy could not be refreshed this round — see §4.
Nothing about the format is claimed as device-verified yet.

## 2. Why a `bl` scan saw nothing, and what the slots really hold

Earlier measurement: 91,684 branch instructions in openable-kext text, **0**
leaving the kext. The calls go through `__TEXT_EXEC,__auth_stubs`:

```asm
adrp x17, #0xfffffff007e33000
add  x17, x17, #0x310
ldr  x16, [x17]
braa x16, x17
```

The kernelcache carries **no** `LC_DYLD_CHAINED_FIXUPS`, so the documented fixup
walk has nothing to read. The on-disk slot values are chained pointers whose
**low 32 bits are a file offset into the kernelcache**; the kernel converts them
to VAs at boot. Measured before adopting it:

| kext | slots | low-32-as-fileoff lands in kernel text |
|---|---|---|
| AppleJPEGDriver | 123 | 82 |
| IOSurface | 174 | 164 |

`lab/kc/indirect_calls.py` implements this decoder, plus arithmetic 16-byte stub
decoding (`adrp`/`add`/`ldr`/`braa`, no capstone needed for four fixed words),
plus a `bl <stub>` / `adrp+ldr+blr` call-site scan.

## 3. First result over the 12 app-openable kexts

```text
com.apple.driver.AppleARMPMU            slots=101 stubs=90  calls=678   targets=87
com.apple.driver.AppleH11ANEInterface   slots=226 stubs=209 calls=8527  targets=203
com.apple.driver.AppleJPEGDriver        slots=82  stubs=73  calls=71    targets=6
com.apple.driver.AppleM2ScalerCSCDriver slots=127 stubs=115 calls=5104  targets=106
com.apple.driver.AppleM68Buttons        slots=78  stubs=70  calls=911   targets=67
com.apple.driver.AppleSEPKeyStore       slots=126 stubs=121 calls=1308  targets=119
com.apple.driver.AppleSPU               slots=165 stubs=149 calls=2151  targets=140
com.apple.driver.AppleSPURose           slots=74  stubs=63  calls=773   targets=60
com.apple.driver.AppleSPUSphere         slots=29  stubs=26  calls=71    targets=25
com.apple.driver.AppleTemperatureSensor slots=61  stubs=55  calls=249   targets=52
com.apple.iokit.IOHIDFamily             slots=195 stubs=171 calls=1426  targets=129
com.apple.iokit.IOSurface               slots=165 stubs=148 calls=1752  targets=137

total: 23,021 call sites, 437 distinct kernel targets, 138 with a name
```

Top targets: `0xfffffff00a8ff3b0` (4,518 calls, unnamed),
`OSMetaClassBase::safeMetaCast` (1,896), `OSMetaClass::OSMetaClass` (1,425),
`OSMetaClass::instanceConstructed` (1,247), `IOLog` (1,225).

**Copy-endpoint answer, exactly as far as it goes:** the one endpoint anchored
by name transfer, `copyoutstr` at `0xfffffff00a8b1ea0`, is **not** in the target
set — no app-openable kext calls it. `copyout`, `copyin` and `uiomove` stay
unnamed on iOS (see `endpoint_anchor_probe.py`: shape similarity 0.054), so the
same statement cannot yet be made about them; that remains the single missing
link between this instrument and a verdict on `kread`.

## 4. Blocker: the helper cannot be launched on the device

```text
$ xcrun devicectl device process launch --device <DEVICE_UDID_14_6> \
      com.sptm-lab.SPBYHelper2 -- -startHelper
Unable to launch com.sptm-lab.SPBYHelper2 because it has an invalid code
signature, inadequate entitlements or its profile has not been explicitly
trusted by the user. (FBSOpenApplicationErrorDomain error 3)
```

The build itself is valid: `codesign` reports
`Identifier=com.sptm-lab.SPBYHelper2`, `TeamIdentifier=D74384M94C`, embedded
profile expiry `2027-09-19T19:40:04Z`, and both `application-identifier` and
`get-task-allow` present. Reinstall (`ideviceinstaller`) and reinstall
(`devicectl device install app`) both report success; launch fails identically.
Device state: connected, unlocked (`unlockedSinceBoot: true`), no passcode
prompt. This is the on-device certificate-trust state, which only a person at
the device can change:

**Settings → General → VPN & Device Management → Developer App → choose the
`D74384M94C` certificate → Trust.**

Until that is done, these cannot be re-verified: `krw status`, the vector push,
`krw_repeat.py run`, and any claim about the new vector set on hardware.

## 5. State of the objective

`kread`/`kwrite` remain `NONE`; `address_select` remains absent; no backend was
registered. This round adds a working caller-side instrument and the vector
data, and removes one blocker (the invisible call graph). It does not add the
address side, which still requires an anchored `copyout`/`uiomove`.

## 6. Reproduce

```sh
python3 lab/decmpfs_sweep.py --out results/decmpfs_vectors_regen --codec both
~/pwnenv/bin/python lab/kc/indirect_calls.py --openable \
    --json lab/tmp_work/indirect_openable_24A446.json
```
