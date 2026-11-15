# coresymbolicationd — device transcripts (2026-11-15, iPhone14,6 / 24A446)

Transport: `iproxy -u <DEVICE_UDID_14_6> 2224:2224` → `/tmp/vtsh "<cmd>"`.
All inputs from uid 501 (`id` → uid=501 mobile throughout).

## cmd=2 (first call) — 181-record ledger
```
xpcsend com.apple.coresymbolicationd cmd=2
  "results" => <array: ...> { count = 181, capacity = 181, contents =
     0: [ 001E4364-F141-3EB6-8DEC-8F1B3DEE47D1, 261128192, 120282512849267, 501, 16384, 177, 7, 0, 0 ]
     1: [ 02DA8A17-A9D3-3B22-9156-DCA052202B78, ... ] ... }
```
Second call → `count = 0` (draining view).

## cmd=6 — status
```
capacity=256  count=21  bytes_total=12025856  uptime=16248.0  version=1
```

## cmd=5 — write a valid minimal TMMapArchive (0x60 B) + entry
```
xpcsend com.apple.coresymbolicationd cmd=5 \
  archive=data:0000000060000000...6000000000... \
  entry=mix:uuid:AABBCCDD11223344556677889900AABB,u64:16384,u64:16384,u64:501,u64:16384,u64:0,u64:0,u64:0,u64:0
→ { count = 5; "write_errno" => 0; "shmem" => 16384 bytes (1 page);
    "results" => [ AABBCCDD-1122-3344-5566-77889900AABB, 295501824, 16384, 501, 16384, 203, 0, 0, 0 ];
    "major_version" => 0; "minor_version" => 0 }
```
Effect: `cmd=6 count` 21 → 22 (archive persisted in daemon storage).

## cmd=4 — read back
```
xpcsend com.apple.coresymbolicationd cmd=4 entry=mix:uuid:AABB…,u64:16384,…,u64:16384,…
→ { "shmem" => 16384 bytes (1 page); "major_version" => 0; "minor_version" => 0 }
```

## Malformed sweep (cmd=5) — crash oracle
```
A_trunc0x40   -> write_errno=6
B_sizemax     -> write_errno=6        ([+4]=0xffffffff)
C_cntmax      -> write_errno=6        ([+8]=0xffffffff)
D_tabmax      -> <empty reply>        ([+0x2c]=0xffffffff, valid checksum)
E_allff       -> write_errno=6
F_tblwalk     -> write_errno=6        ([+0x58]=4, valid checksum)
G_tblwalk_big -> write_errno=6        ([+0x58]=0x60, valid checksum)
uptime before = 16972.0 ; uptime after = 16972.0   (no crash, no respawn)
id -> uid=501(mobile) euid=501(mobile) gid=501(mobile)
```

## Protocol facts confirmed
- `cmd` 0/1 → empty; 2/3 → `filters`; 4/10 → `entry`; 5 → `archive`|`archive_shmem` + `entry`;
  6 → status; 7 → is_valid; 8 → root-only (no-op for uid 501); 9 → `free_capacity`.
- Non-root entry uid is forced to euid (501); `matches()` is uid-scoped.
