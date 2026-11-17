# SPTM race v2: kernel R/W audit

**Inputs**

- `/Users/USER/Downloads/1E3810EE-3BB1-4339-9A75-BA51979A42A4-SPTM_race_v2.ipa`
- `/Users/USER/Downloads/sptm_20261108_130640.log`
- Extracted debug binary: `Payload/SPTM.app/SPTM.debug.dylib`
- Device log target: iPhone14,6, iOS 27.0.1, build 24A446, A15

## Verdict

No verified kernel read/write primitive was found in this IPA or run. The binary contains several planned or post-primitive R/W backends, but the observed execution never crosses from user-controlled GPU/IOSurface memory into kernel memory.

The diagnostic result labelled `GPU kR/W: PASS` is a false positive for a kernel-R/W claim. The same line reports `kslide=0x0`, `kbase=0x0`, and `attempts=0`; the preceding scan reports zero kernel pointers. The verified operations are user GPU buffer, CPU mapping, and IOSurface read/write operations.

## Runtime evidence

From `sptm_20261108_130640.log`:

- Deep GPU scan: `1 mapped, 0 pages w/kptrs, 0 total kptrs`.
- Kernel-slide scan: `kslide leak failed — no kernel pointer found`.
- Reported GPU-R/W result: `pipe[-1] kslide=0x0 kbase=0x0 attempts=0`.
- GPU-to-CPU verification echoed `0xdead1337cafe0000`.
- GPU-to-IOSurface verification echoed `0xaaaabbbbccccdddd`.
- IOSurface UAF stage: `dangling=YES realloc=YES kread=no kwrite=no`.
- MMCO OOB stage: `kwrite=no corrupt=0x0`.
- Full chain: `kread/kwrite: FAIL / FAIL`, `0/5` stages completed.

Those are useful reachability observations, but none is a kernel data read or a kernel-targeted write.

## Static path audit

### GPU PT path

The shipped debug dylib exports `_krw_kread64` at `0xb01ac` and `_krw_kwrite64` at `0xb0404`. Both functions:

1. Require an internal overlap/ready state.
2. Write a PTE-shaped qword into a GPU-accessible buffer.
3. Use Metal to read or write another GPU-buffer offset.
4. Restore the previous mapping.

The implementation does not itself establish a kernel-page-table destination. `_krw_leak_kslide` scans the overlap buffer for kernel-shaped pointers, and the device run found none. Therefore these functions currently operate on user GPU mappings only.

### SPTM physical backend

`_sptm_phys_read64` (`0xb3364`) and `_sptm_phys_write64` (`0xb3790`) are genuine physical-mapping helpers once their private state is initialized. They forge a PTE for a physical page, invalidate the local TLB, and access a mapped CPU address.

That does not make them an independent entry primitive. `_chain_run_sptm_bypass` calls `_sptm_phys_init` only after its earlier bypass-state gates are satisfied, and the bundled experiment notes explicitly classify this module as **“SPTM Physical R/W Bypass (Post-kR/W)”**. The supplied run log contains no successful physical initialization or physical read/write result. This is a downstream capability, not the missing first primitive.

### F4 surface path

`_f4_kexec_kread64_via_surface` (`0x4e8c0`) and `_f4_kexec_kwrite64_via_surface` (`0x4e93c`) dispatch through calibrated state/function pointers. They are wrappers around a separate kexec/window path; they do not create a primitive when calibration or the underlying pointer is absent. No successful F4 kernel read/write appears in the MiPhone log, and the IPA experiment notes describe the F4 path as still under investigation.

## Artifact mismatch

The IPA's embedded `EXPERIMENT_LOG.md` describes an iPhone17,2/A18 target, while the supplied run log is iPhone14,6/A15 on build 24A446. Constants or conclusions copied from the embedded A18 notes must not be treated as validated for MiPhone.

## Related observations

The scaler pointer test returning `KERN_INVALID_ADDRESS` for every kernel-shaped value validates only uniform rejection; it does not dereference or leak a kernel pointer. The GPU scan's echoed marker values likewise demonstrate controlled user mappings, not kernel access.

## Bottom line

This artifact set does not contain a working kread+kwrite for MiPhone. The closest unverified kernel-side lead remains the 24A446 IPC request-table write-shaped path documented in `results/ipsw_kern_write_hunt_24A446.md`, but it has no demonstrated app-controlled corruption or paired read primitive. The current repo-side SPTM adapter is correctly fail-closed until a real backend is demonstrated.
