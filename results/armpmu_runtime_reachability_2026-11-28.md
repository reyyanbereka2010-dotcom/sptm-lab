# Runtime observation — ARMPMU user-client reachability on MiPhone (24A446)

<!--
[INPUT]: com.sptm-lab.SPBYHelper2 builtins probe -methods / reg / id (device, read-only);
         results/svcscan_openable_24A446.txt (earlier live census);
         lab/kc/store_taint.py --kext; lab/kc/indirect_calls.py Image/slots.
[OUTPUT]: this receipt; lab/tmp_work/store_taint_embeddedtempsensor.json;
          kern rw/krw_pin.json runtime_observation.
[POS]: round-12 runtime half of the ARMPMU lead: which ARMPMU-named user clients
       the app can actually open, and whether their kext was censused.
-->

Date: 2026-11-28
Device: `MiPhone` `<DEVICE_UDID_14_6>`, iPhone14,6, iOS 27.0.1 `24A446`, uid 501.
Operations: IOServiceOpen/close, registry read, empty-argument selector sweep. No flashing,
no reboot, no write.

## 1. Which ARMPMU classes are user-reachable [O]

| class | registry / open from the container | owning kext |
|---|---|---|
| `AppleARMPMUPowerSource` — owns the open lead `0xfffffff0082f2548` | **not present** in the registry (`reg` → "not present"); no user client | `com.apple.driver.AppleARMPMU` |
| `AppleARMPMUPowerSensor` | opens at type 2 (`conn=0xb98f`); type 0 → `kIOReturnBadArgument` | `com.apple.driver.AppleEmbeddedTempSensor` (code `0x…088a2c8c`, vtable `0x…07d9b8a8`) |
| `AppleARMPMUTempSensor` | opens at type 2 (`conn=0xf13f`); type 0 → `kIOReturnBadArgument` | `com.apple.driver.AppleEmbeddedTempSensor` |

The earlier live census (`results/svcscan_openable_24A446.txt`: 1,649 nodes, 392 classes)
already listed both sensor clients as openable at type 2; today's run re-confirms it.

Empty-argument selector sweep, both clients, selectors 0..39: **all `kIOReturnBadArgument`**
(s0–s39 read in full for `AppleARMPMUPowerSensor`; s0–s39 for `AppleARMPMUTempSensor`).
That is the signature of struct-input selectors (or a non-external-method dispatch), not of
an open surface with scalar-only methods.

## 2. Consequence for the lead

The function `0xfffffff0082f2548` belongs to `AppleARMPMUPowerSource`, which has **no user
client and no registry entry**. Nothing an app can open reaches that class's methods through
a user-client path. The lead is therefore not an app-reachable write surface on this build;
its remaining interest is kernel-internal (power-source registration), unreachable from
the container without another primitive.

## 3. The kext that *is* reachable was not censused — now it is [O]

`com.apple.driver.AppleEmbeddedTempSensor` was absent from the 12-kext store census.

```text
store_taint --kext com.apple.driver.AppleEmbeddedTempSensor
  A(kernel field)=0   B(input bytes)=0   B unguarded=0
GOT imports: 69 slots, none of copyin / copyout / copyinstr
com.apple.driver.AppleARMPMU: 101 slots, none of copyin / copyout / copyinstr
```

No caller-derived store and no copy-side surface in either kext. 13 app-reachable kexts are
now covered by the store census; all negative.

## 4. Helper defects observed (not fixed in the pinned build)

- `reg AppleARMPMUPowerSensor` / `reg AppleARMPMUTempSensor` crash the helper process
  (connection closed mid-command; relaunched twice with `devicectl … -- -startHelper`).
- `probe NAME TYPE` in the installed build opens type 0 and treats the type as a second
  service name; `JBApp/SSHServer.swift` already carries the fix, but `lab/krw_build.sh`
  pins commit `cacdf228`, so the installed helper predates it.

## 5. State

`kread backend: NONE`, `kwrite backend: NONE`, `address_select_implemented = []`.
The goal "kern write repeatable on MiPhone" is not met; this receipt closes the lead, it
does not open a primitive.
