<!--
[INPUT]: hash-pinned 24A446 and 24B156 kernelcaches, the COW helper-family
        receipt, and the remaining indirect callback sites in vm_fault_page and
        vm_object_update.
[OUTPUT]: build-specific callback ABI and source/destination classification for
          the remaining COW write-back hypothesis.
[POS]: host-only closure of the direct source-page write-back question. It does
       not claim that every stripped pager provider or COW lifetime path is
       globally safe.
-->

# COW indirect callback recheck — 2026-11-27

Date: 2026-11-27  
Scope: host-only static analysis of iOS 27.0.1 `24A446` and iOS 27.2.1
`24B156`. No MiPhone I/O, installation, recovery, firmware operation, or
trigger construction was performed.

## Callback evidence

| Build | Function | Indirect site(s) | Callback ABI | Verdict |
|---|---|---|---|---|
| 24A446 | `vm_fault_page` `0xfffffff00a2f8c00` | `0xfffffff00a2f9764` | Loads `pager->ops + 0x20` (`memory_object_data_request`) and passes offset, `0x4000` size, access flags, and fault-info state. | Page-in request. No source-page or caller-selected destination pointer. |
| 24A446 | `vm_object_update` `0xfffffff00a2f1118` | `0xfffffff00a2f1ac0`, `0xfffffff00a2f1c34`, `0xfffffff00a2f1f30` | Loads `object->pager->ops + 0x28` (`memory_object_data_return`) and passes pager, offset, size, residual/error storage, and flags. | Synchronous pager return/pageout path. No raw source-page pointer or caller-selected destination. |
| 24B156 | `vm_fault_page` `0xfffffff00a339330` | `0xfffffff00a339e94` | Same `+0x20` `memory_object_data_request` pattern. | Same scoped negative. |
| 24B156 | `vm_object_update` `0xfffffff00a33151c` | `0xfffffff00a331f2c`, `0xfffffff00a332194`, `0xfffffff00a332484` | Same `+0x28` `memory_object_data_return` pattern. | Same scoped negative. |

## COW interpretation

- The `vm_fault_page` callback requests data for the faulting object. It does
  not receive a pointer to the source page and is not a copy-back operation.
- The COW copy path selects the fault-side copy page, copies source contents
  into that page, and performs source-page cleanup. The reviewed callback
  arguments do not redirect that copy into the source page.
- `vm_object_update` may return dirty data from the object currently being
  updated to its backing pager. That is backing-store/pageout activity, not a
  write into the shadow/source VM page.
- Object locking and paging-state updates surround the callbacks in both
  builds. The calls are synchronous across the reviewed callback interval.

## Verdict

The specific hypothesis that an app-reachable IOSurface COW path uses these
remaining indirect callbacks to write back into the source object/page is a
**scoped clean negative**. The direct COW helper family is therefore closed
for this source-page-write-back question.

This does not close every stripped pager-provider implementation, unrelated
COW lifetime path, or the broader CVE-2026-112576 impact question. Those remain
separate open leads. No arbitrary kernel read, arbitrary kernel write, or
kernel R/W primitive was demonstrated.
