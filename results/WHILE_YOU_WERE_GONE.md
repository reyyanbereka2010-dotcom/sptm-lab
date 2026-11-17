# Left running (2026-11-05)

You said you would not be back. These keep going until the Mac sleeps, the phone dies, or someone kills them.

| What | Where |
|------|--------|
| Phone Site2 campaign | `ipclong` in SPBY Helper. Watchdog restarts it for another 24h when under 15 min remain or it has stopped. Do not force-quit the app. |
| Full kernel text walk | `lab/kc/scan_discarded_csel.py` → `results/discarded_csel_stores.txt` |
| Repeating hunt | `lab/run_hunt_until_killed.sh` → `results/hunt_until_killed.log` |
| Ghidra kernel/SPTM/TXM cycle | `lab/run_ghidra_forever.sh` → `results/ghidra_forever.log` |

Stop later:

```sh
pkill -f run_hunt_until_killed.sh
pkill -f run_ghidra_forever.sh
python3 lab/spby_remote.py --host 192.0.2.50 run "ipclong stop"
```

No kernel write has been demonstrated. Site2 at `0xfffffff00a215050` is still the confirmed check-vs-store shape.
