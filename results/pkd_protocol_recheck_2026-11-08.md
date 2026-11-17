# PlugInKit daemon protocol recheck — 2026-11-08

## Target

- Device: iPhone14,6 / A15 / t8110
- OS: iOS 27.0.1, build 24A446
- Client: rebuilt and reinstalled `com.sptm-lab.SPBYHelper2`
- Client identity after the probes: `uid=501 euid=501 gid=501`

## Static protocol recovery

The local macOS PlugInKit framework exports the request constants used by the
same daemon family. Runtime resolution recovered these values:

| constant | value |
|---|---|
| `PKDRequestKey` | `request` |
| `PKDVersionKey` | `version` |
| request values | `add`, `remove`, `bulk`, `match`, `ready`, `access`, `annotate`, `bulk-annotate`, `find` |
| `PKDUUIDKey` | `uuids` |
| `PKDRulesKey` | `rules` |
| `PKDFlagsKey` | `flags` |

The macOS daemon disassembly shows `match` reads an XPC UUID from `uuids`,
`ready` reads an array of UUIDs from the same key, and both `match` and `ready`
then enter PlugInKit matching logic. This is a protocol description from the
local 517 daemon, not proof that every 24A446 implementation detail is
identical.

## Live results

Using the exact `request`/`version` framing against
`com.apple.pluginkit.pkd` reached request-specific validation:

| request | response |
|---|---|
| `match` with `uuids=<xpc UUID>` | one `matches` dictionary entry containing a 7,913,472-byte plist-like data object |
| `ready` with `uuids=<xpc UUID array>` | `no such plugin (uuid not found)` |
| `find` | `Cannot locate PlugIn` |
| `annotate` | `invalid request format (bad annotations dictionary)` |
| `bulk-annotate` | `invalid request format (bad annotations dictionary)` |
| `add` | `caller lacks entitlement for this operation` |
| `remove` | `invalid request format` |
| `bulk` | empty dictionary reply |
| `lockdown` | `unrecognized request` |

The helper's XPC sender was rebuilt to use `xpc_dictionary_set_uuid` directly
for UUID fields. The corrected plural key reached the match handler and
returned a large serialized metadata object. The ready handler reached the
plugin lookup and rejected the synthetic UUID normally. No daemon crash,
connection loss, file-write effect, or state change was observed.

## Result

The root-daemon surface is reachable and its exact request dispatcher is now
mapped, but the reachable operations do not provide a privilege transition.
The only immediately mutating-looking operation (`add`) is stopped by an
entitlement check before request data is consumed. The helper remained uid
501; no kernel R/W, credential mutation, or uid-0 transition was demonstrated.
