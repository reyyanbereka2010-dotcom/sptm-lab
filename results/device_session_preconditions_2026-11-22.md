# Device session preconditions — MiPhone

Date: 2026-11-22  
Device: MiPhone, iPhone14,6, iOS 27.0.1, build 24A446

## Airplane Mode

The research harness cannot enable Airplane Mode. iOS does not expose a
third-party API that changes this system setting, and an ordinary app cannot
remain resident 24/7 to reapply it after power-on.

For an offline device session, enable Airplane Mode manually in Settings or
Control Center before connecting the phone. Treat that as an operator-set
precondition. Do not report it as applied by the harness.

## Current connection state

The earlier check reported MiPhone as `unavailable`, with pairing still
present. After reconnect, `devicectl` reported the phone as `connected` and
the G17/G18 and G7 device runs completed on 24A446. The USB SSH forward was
restored when the helper was needed, but the current installed bundle is the
new G7 observer requested by the operator, not the old SSH helper.

If the phone becomes unavailable again, error 4016 blocks device installation,
launch, and log pull. That state does not constitute a clean negative.

Status: **OPEN — reconnect and unlock MiPhone, then verify Airplane Mode before
the next device run.**
