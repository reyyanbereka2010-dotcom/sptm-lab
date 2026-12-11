# iPhone 16e firmware set — install order

Target device: `iPhone17,5` (iPhone 16e, board `V59AP`, t8140), UDID `<DEVICE_UDID_16E>`.
Host: macOS, `idevicerestore 1.0.0-git-ed14f06` (libirecovery 1.4.0, libtatsu 1.0.5).

## Signing state at 2026-11-30

| Order | Version | Build | Size | Signed | Action |
|-------|---------|-------|------|--------|--------|
| 1 | iOS 26.4.1 | 23E254 | 10.71 GB | **No** | Already installed; re-flash impossible |
| 2 | iOS 27.2.1 | 24B156 | 12.10 GB | Yes | Restore |
| 3 | iOS 27.3 beta | 24C5037i | 12.43 GB | Yes | Restore |

Signing sources: `api.ipsw.me/v4/device/iPhone17,5?type=ipsw` (23E254 `signed=false`, 24B156 `signed=true`) and the AppleDB catalog (`signed` list for 24B156 and 24C5037i contains `iPhone17,5`; the 23E254 list does not).

## Pinned artifacts

### 1. iOS 26.4.1 — 23E254 (not signed)

```text
https://updates.cdn-apple.com/2026SpringFCS/fullrestores/122-28556/EB4B373E-CE25-4B71-A5E1-60CE9A35712B/iPhone17,5_26.4.1_23E254_Restore.ipsw
```

The device already reports `ProductVersion 26.4.1`, `ProductBuildVersion 23E254`. Apple no longer signs this build, so a TSS ticket cannot be obtained and `idevicerestore` will fail at the ticket request. Step 1 is satisfied by the current device state.

### 2. iOS 27.2.1 — 24B156 (signed)

```text
https://updates.cdn-apple.com/2026FallFCS/df2c0b32-ff11-47da-82f5-6cfa1f893c92/iPhone17,5_27.2.1_24B156_Restore.ipsw
size   12097405031
sha256 0fd7e33ec1accdecb5461978c5ee099252124df0331209c713042a5b7d9abe94
```

### 3. iOS 27.3 beta — 24C5037i (signed)

```text
https://updates.cdn-apple.com/2026FallSeed/5760d0b4-6c20-444d-a7c3-63e4fcff54eb/iPhone17,5_27.3_24C5037i_Restore.ipsw
size   12434948433
sha256 38d2ef8a35a2a87d8bedebe6d521fc4b4054533a1ce607652b87d26371f6a5f6
```

Released 2026-11-03. Build train `24C` is later than `24B`, so this restore is an upgrade from 27.2.1.

## Restore commands

```sh
# update (preserves user data)
idevicerestore -u <DEVICE_UDID_16E> -y <ipsw>

# full erase (wipes all data)
idevicerestore -u <DEVICE_UDID_16E> -e -y <ipsw>
```

Device must be in recovery mode; `ideviceenterrecovery <DEVICE_UDID_16E>` sends it there from normal mode.
