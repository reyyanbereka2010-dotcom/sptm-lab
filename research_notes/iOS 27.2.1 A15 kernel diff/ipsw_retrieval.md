# Exact IPSW retrieval and Apple metadata

### Takeaway

The exact public IPSW for the A15 iPhone SE (3rd generation) target `iPhone14,6` was available and downloaded from Apple's CDN. The file is `iPhone14,6_27.2.1_24B156_Restore.ipsw`; the live CDN object returned HTTP 200, and the catalog record marked it signed. The direct Apple object is [the Apple CDN IPSW](https://updates.cdn-apple.com/2026FallFCS/79176c45-132f-44d8-8f2b-7d8330ece2c3/iPhone14,6_27.2.1_24B156_Restore.ipsw).

### Cited Findings

- Exact target: `iPhone14,6`, version `27.2.1`, build `24B156`, file size `11104859103` bytes, signed according to the [live IPSW API record](https://api.ipsw.me/v4/device/iPhone14,6?type=ipsw).
- Exact Apple CDN URL: `https://updates.cdn-apple.com/2026FallFCS/79176c45-132f-44d8-8f2b-7d8330ece2c3/iPhone14,6_27.2.1_24B156_Restore.ipsw`.
- Release metadata from the [live target API record](https://api.ipsw.me/v4/device/iPhone14,6?type=ipsw): `releasedate=2026-11-09T18:27:13Z`, `uploaddate=2026-11-06T23:20:51Z`, `signed=true`, `sha1sum=a6778f154f43b96b7a6f2f528cee2f7036198c2c`, `md5sum=2eaa697bab94738ef6d5b7851d26c9e5`, `sha256sum=358546719203901eb4885ed76fd54c9ff1e04658628d287f9660bee93bd07100`.
- Apple CDN headers for the exact object were: `Content-Type: binary/octet-stream`, `Content-Length: 11104859103`, `Server: AmazonS3`, `Last-Modified: Fri, 06 Nov 2026 23:20:51 GMT`, `ETag: 44bef1f1abd265cf7246f9cb47a37bfd-1324`, `x-amz-server-side-encryption: AES256`, `x-amz-meta-digest-sha256: 358546719203901eb4885ed76fd54c9ff1e04658628d287f9660bee93bd07100`, `x-amz-version-id: sfaXmB6Lv6atCK0gyxiCaDluuavbTpc9`, and `Accept-Ranges: bytes`. These values came from a HEAD request to the [Apple CDN object](https://updates.cdn-apple.com/2026FallFCS/79176c45-132f-44d8-8f2b-7d8330ece2c3/iPhone14,6_27.2.1_24B156_Restore.ipsw).
- The [27.2.1 IPSW API listing](https://api.ipsw.me/v4/ipsw/27.2.1) was used only for discovery/cross-checking. The downloaded object and its internal BuildManifest were verified against Apple-hosted bytes and metadata.
- Apple’s official [security releases index](https://support.apple.com/en-us/100100) currently exposes iOS/iPadOS 27.2 as the latest detailed security release page; it did not expose a separate 27.2.1 security-content page at retrieval time. The absence of a 27.2.1 bulletin is recorded as a gap, not evidence that 27.2.1 has no security changes.

### Inferences

- The target is the exact A15/iPhone SE 3 identifier requested, not a generic t8110-family image. The downloaded archive's BuildManifest independently confirms `SupportedProductTypes=['iPhone14,6']`.
- The CDN checksum metadata and the API checksum metadata agree exactly. The local SHA-1 and SHA-256 also agree with those values, so the file is the Apple object identified by the target record.

### Gaps

- Apple had not published a separate detailed 27.2.1 security bulletin in the official index when this was recorded. Any CVE mapping for 24B156 therefore remains a firmware-diff inference unless Apple publishes a 27.2.1 bulletin.
- Catalog records are not treated as proof of Apple authenticity. The authenticity checks here are the direct Apple CDN URL, CDN headers, local hashes, ZIP integrity, and the internal BuildManifest.

# BuildManifest and integrity verification

### Takeaway

The IPSW was saved as raw data under `/path/to/sptm-lab/firmware_27_2_1/`. It was not mounted, restored, installed, launched, or executed. ZIP parsing, BuildManifest parsing, and component extraction were data-only operations.

### Cited Findings

Local file: `/path/to/sptm-lab/firmware_27_2_1/iPhone14,6_27.2.1_24B156_Restore.ipsw`.

Download command:

```sh
mkdir -p firmware_27_2_1
curl --fail --location --retry 5 --retry-delay 5 --continue-at - --output 'firmware_27_2_1/iPhone14,6_27.2.1_24B156_Restore.ipsw' 'https://updates.cdn-apple.com/2026FallFCS/79176c45-132f-44d8-8f2b-7d8330ece2c3/iPhone14,6_27.2.1_24B156_Restore.ipsw'
```

Exact local integrity output:

```text
size_bytes=11104859103 path=firmware_27_2_1/iPhone14,6_27.2.1_24B156_Restore.ipsw
sha1:
a6778f154f43b96b7a6f2f528cee2f7036198c2c  firmware_27_2_1/iPhone14,6_27.2.1_24B156_Restore.ipsw
sha256:
358546719203901eb4885ed76fd54c9ff1e04658628d287f9660bee93bd07100  firmware_27_2_1/iPhone14,6_27.2.1_24B156_Restore.ipsw
zip-test:
zip_test_exit=0
```

BuildManifest parsing was performed with Python `zipfile` and `plistlib` against the downloaded archive; no archive payload was executed. Exact parsed output:

```text
entries 118
ProductBuildVersion 24B156
ProductVersion 27.2.1
SupportedProductTypes ['iPhone14,6']
BuildIdentities 2
identity 0 {'DeviceClass': 'd49ap', 'Variant': 'Customer Erase Install (IPSW)', 'RestoreBehavior': 'Erase'}
identity 1 {'DeviceClass': 'd49ap', 'Variant': 'Customer Upgrade Install (IPSW)', 'RestoreBehavior': 'Update'}
```

Selected target BuildManifest paths:

```text
KernelCache: kernelcache.release.iphone14c
RestoreKernelCache: kernelcache.release.iphone14c
RestoreRamDisk: 141-10399-248.dmg
Ap,SecurePageTableMonitor: Firmware/sptm.t8110.release.im4p
Ap,TrustedExecutionMonitor: Firmware/txm.iphoneos.release.im4p
ANE: Firmware/ane/h14_ane_fw_bia_d6x.im4p
AVE: Firmware/ave/AppleAVE2FW_H14.im4p
DCP: Firmware/dcp/iphone14d49dcp.im4p
SEP: Firmware/all_flash/sep-firmware.d49.RELEASE.im4p
OS: 141-08816-224.dmg.aea
OS HashMethod: sha2-384
```

Selected target manifest hashes:

```text
KernelCache digest: d589d068e32069350c251a514b3e406c7409bfc54e821044d3eaa805e0b41a0d6274a774f2a751c18affd35515d801a5
RestoreKernelCache digest: 239ed024e1c60c9b8e8a9632fa79c878da4956db924f7a7cf93504964f1c5d85b78a862489e116a0a50a06db30c7eec1
Ap,TrustedExecutionMonitor digest: d1f47d55fd17c64cc83b06458acc1d06b1a1897174332c61e63b92fee0083a119b59d366676ab973a73b610168360f3b
ANE digest: b02a19c1e609c7e8e15af0cc7bc1cae3d5e8e489fe0c7eb07e2ea0837f57b0ec3334bbbfd00371b689c1f98ff9e213e2
AVE digest: c0629345714ad79a5f8a3ee65cb6cfa4c18d029849259645352071a4530ef47552db2c8c613a16273ed115c577b99263
DCP digest: ae823d90e0b95927a1a909af93124f298a453b3da7b7cdcafdfd837f8371abd54a49dd9693466d998230e95f7f8b47fb
SEP digest: 6d097c4429f36e1e2652cc53a3b8057d714a4b9e98090837b5f9d6537038cd2ac6228be9ddfb4c989151e17989771ea8
SystemVolume digest: 5ede16aea09c54acec3b89b2e9f9556106703e63882588bbd2fc57a6aaaf61b69009ccccd53bb36a34d6e99f4af498b4
DeviceTree digest: 38d5822317fa6f903fceeeec414068e59689175c1dfcb84fad466b325b57bdbfdfa6bccf42005754147af708b1d06a86
StaticTrustCache digest: 87853a6d6051c9a3f16dbfe0a8c5eea47dfcd5908fc373aa264195c9124e4e47fbfefedd9a178bb7c384de2e9f91a102
```

### Inferences

- BuildManifest validation is stronger than filename matching: it reports build `24B156`, version `27.2.1`, and only `iPhone14,6` as a supported product type.
- The archive contains two restore identities for the same `d49ap` class: erase/install and update.

### Gaps

- This record verifies the IPSW container and manifest metadata. It does not independently validate Apple's signing chain or perform a restore, and no restore was attempted by design.

# 27.2 to 27.2.1 static security diff

### Takeaway

For the exact A15 target, 27.2.1 does not show a new functional kernel or targeted driver code delta in the inspected regions. The kernel has 1,824 differing bytes, but the code/const comparison across all 256 kernel fileset entries found only one changed code-or-const section, and its 74 changed bytes are embedded AppleFSCompression source-path strings. The inspected IOSurface, scaler, AVE, ANE, DART, JPEG, DiskImages, APFS, kernel, and DCP code sections are unchanged.

### Cited Findings

Base comparison image: `/path/to/sptm-lab/iPhone14,6_27.2_24B119_Restore.ipsw`.

Base manifest facts:

```text
ProductBuildVersion 24B119
ProductVersion 27.2
SupportedProductTypes ['iPhone14,6']
BuildIdentities 2
DeviceClass d49ap
```

Kernel extraction used `/opt/homebrew/bin/ipsw` version `3.1.739` with `ipsw extract --kernel`; the extracted kernel files were treated as data. Exact comparison output:

```text
target: firmware_27_2_1/inspection/27.2.1/24B156__iPhone14,6/kernelcache.release.iPhone14,6
base:   firmware_27_2_1/inspection/27.2/24B119__iPhone14,6/kernelcache.release.iPhone14,6
both size: 67698688 bytes
base sha256:   61b0a7e7511993bed11d591654addd989da1876f95e0c34c9d8b73512a220974
target sha256: 7963edd87f23329267f7edde470914e2257cad059a43d5dd56290ca99157cda4
cmp: different_bytes=1824
byte-diff run count: 124
kernel fileset entries: base=256 target=256
changed_code_or_const_sections: 1
('com.apple.AppleFSCompression.AppleFSCompressionTypeZlib', ('__TEXT','__cstring'), 'bytes', 74, 2093, 'b139824eb79ef010', 'df60a01510e4a0a9')
```

The only changed kernel code-or-const section contains build/source path strings:

```text
base:   /Library/Caches/com.apple.xbs/DA9B7F62-AD1A-4989-9C55-83E79CFB3FB1/TemporaryDirectory.RjpMJC/Sources/AppleFSCompression/Compressors/Zlib/compressorKext.c
target: /Library/Caches/com.apple.xbs/8E21A528-3F76-4AF6-ABE0-4A02767CCC33/TemporaryDirectory.gRjX4D/Sources/AppleFSCompression/Compressors/Zlib/compressorKext.c
```

Targeted kext section comparison was byte-for-byte unchanged for `__TEXT_EXEC.__text`, `__TEXT.__cstring`, `__TEXT.__const`, and `__DATA_CONST.__const` where present in each pair:

```text
com.apple.kernel: __TEXT_EXEC.__text size 9010852 changed=False diff=0
com.apple.filesystems.apfs: __TEXT_EXEC.__text size 1393084 changed=False diff=0
com.apple.iokit.IOSurface: __TEXT_EXEC.__text size 214580 changed=False diff=0
com.apple.driver.AppleM2ScalerCSCDriver: __TEXT_EXEC.__text size 1314352 changed=False diff=0
com.apple.driver.AppleH11ANEInterface: __TEXT_EXEC.__text size 1391540 changed=False diff=0
com.apple.driver.AppleAVE2: __TEXT_EXEC.__text size 1916664 changed=False diff=0
com.apple.driver.AppleJPEGDriver: __TEXT_EXEC.__text size 186760 changed=False diff=0
com.apple.driver.AppleDiskImages2: __TEXT_EXEC.__text size 75060 changed=False diff=0
com.apple.driver.AppleT8110DART: __TEXT_EXEC.__text size 66208 changed=False diff=0
com.apple.driver.AppleMobileDispH14P-DCP: __TEXT_EXEC.__text size 329952 changed=False diff=0
```

Raw component extraction/diff output:

```text
AppleAVE2FW_H14.im4p base=2474361 new=2474361 diff_bytes=0
DeviceTree.d49ap.im4p base=48315 new=48315 diff_bytes=0
aopfw-iphone14caop.RELEASE.im4p base=2457625 new=2457625 diff_bytes=36
h14_ane_fw_bia_d6x.im4p base=1654809 new=1654809 diff_bytes=0
iphone14d49dcp.im4p base=1914995 new=1914998 diff_bytes=1902639
iphone14d49dcp_restore.im4p base=1916388 new=1916389 diff_bytes=726507
sep-firmware.d49.RELEASE.im4p base=5327086 new=5327086 diff_bytes=5305608
sptm.t8110.release.im4p base=202750 new=202750 diff_bytes=0
txm.iphoneos.release.im4p base=224174 new=224174 diff_bytes=0
```

Raw component SHA-256 output:

```text
AppleAVE2FW_H14.im4p base/new: 9ed307907d376602e1a36d6c2a0311cccfc73b0b48ec6c854b70759089c13115
DeviceTree.d49ap.im4p base/new: a4d0904f524ff05d6b9ce3232ea72094a25a4f009d352a1adf3b874af20229cb
aopfw-iphone14caop.RELEASE.im4p base: a95503cb47006daf0bcf284de4f3767be17b8d5b88dc55c4067cc007bd86982b
aopfw-iphone14caop.RELEASE.im4p new:  e627052e290122b1347500c2c4c68f3dbf54c0e7a25ec3e5044cda62583aa9d2
h14_ane_fw_bia_d6x.im4p base/new: 095b74d8b2973601ad422b51ece08e960a6d4c6baaabad7ddd5205cd5630a7a3
iphone14d49dcp.macho base: e3402b22a03c6697e4fc5ee92c2757563e9db3f55a8b0e5846f4415304f4e387
iphone14d49dcp.macho new:  abddc4382de13d61e81ac23b339cfa296213792fe7ab4e38d324996ab4cc67ca
iphone14d49dcp_restore.macho base: 1e1b2dda608794d815a2cb7f49e9bb1d0efacd29ab4969e7a389c2630ea928ea
iphone14d49dcp_restore.macho new:  37045ce7696529d54c3cfa7c63db1668bb3d306fbdf282c5a831b5ef9d71f1e8
sep-firmware.d49.RELEASE.im4p base: 5c5c57dc4f217c6e241d9166a0b08d0c79e75046e5de37f985438d13907421bc
sep-firmware.d49.RELEASE.im4p new:  1e5b63ce6084182fa9298565b547c614fc8881799557ccbd732477427e97d9e3
sptm.t8110.release.im4p base/new:  a681f086b6e765787e663214d879f53ca6319afa2fcea37495e90050eddd3818
txm.iphoneos.release.im4p base/new:   284e5413dfd447dc81c8840e92748dc8a390b474142f390c1fddee1ac1c716b
```

Safe DCP Mach-O section comparison:

```text
main DCP: __TEXT.__text size 2373652 diff 16; __DATA.__data size 964732 diff 3; _rtk_data_uuid size 64 diff 16
restore DCP: __TEXT.__text size 2360636 diff 15; __DATA.__data size 964732 diff 3; _rtk_data_uuid size 64 diff 15
all other file-backed DCP sections equal
```

The DCP section differences correspond to UUID/data metadata; no functional DCP instruction delta was observed. SEP changed substantially as an opaque firmware component, but this static review did not treat that as an app-reachable kernel read/write primitive.

The official [iOS 27.2 security content](https://support.apple.com/en-us/149230) remains the relevant published advisory baseline. It includes kernel-memory-impacting issues in components such as IOSurface, AVEVideoEncoder, Apple Neural Engine, IOStorageFamily, and IOMobileFrameBuffer, but it does not establish a new 27.2.1 delta.

### Inferences

- For the requested kernel read/write hunt, the 27.2.1 versus 27.2 A15 delta does not identify a new functional sink in the kernel, IOSurface, scaler, AVE, ANE, DART, JPEG, DiskImages, APFS, or DCP code inspected here.
- SPTM, TXM, ANE, AVE, and DeviceTree bytes are unchanged between these two target IPSWs. The manifest changes include kernel/restore-kernel, DCP, SEP, ramdisk, trust-cache, and boot artifacts, but the functional code checks above did not show a new app-reachable kernel primitive.
- This is a negative static-diff result, not proof that the firmware is free of vulnerabilities and not proof that all components or all runtime behavior are equivalent.

### Gaps

- No live device test, app launch, restore, install, kernel panic trigger, or exploit execution was performed.
- SEP was not semantically reverse-engineered; its large byte delta is recorded but not assigned a vulnerability meaning.
- The official Apple 27.2.1 security bulletin was not available at retrieval time, so the diff cannot be mapped to an Apple CVE advisory beyond the published 27.2 baseline.
