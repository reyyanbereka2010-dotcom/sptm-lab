#!/bin/bash
# ─────────────────────────────────────────────────────────────────────────────
# cowtest_run.sh — build, deploy and run the copy-on-read instrument on MiPhone.
#
# RUN THIS IN YOUR OWN TERMINAL APP (not through the agent). The agent's shell has
# lost access to launchd/dirhelper on this Mac, which breaks xcodebuild, ssh and
# devicectl for anything it spawns; your Terminal is unaffected.
#
#   bash ~/sptm-lab/lab/cowtest_run.sh
#
# What it does:
#   1. builds the harness (with the `cowtest` command: counter snapshot → map our
#      own code-signed image and take a memory entry → call IOSurfaceRootUserClient
#      selector 9 with an 8 KB OOL structure input → counter snapshot → deltas)
#   2. installs + launches it on the phone
#   3. runs the experiment and prints the counters around it
#
# The IOSurface call uses the stock IOConnectCallStructMethod, whose OOL buffer is
# ANONYMOUS (not code-signed), so this is the CONTROL: it should still move
# vm.copied_on_read_kernel_map if the kernel-map copy-on-read path is reachable.
# If it does, the next step is the code-signed variant (hand-built io_connect_method
# whose OOL region points at our own mapped signed image) — that is the bug case.
# ─────────────────────────────────────────────────────────────────────────────
set -u
UDID=<DEVICE_UDID_14_6>
SRC=/Users/USER/.hermes/cache/scratch/spby_verify/src_heap
APP="$SRC/dd_heap/Build/Products/Release-iphoneos/VTDraw.app"
LAB=/path/to/sptm-lab
RUN() { (cd "$LAB" && ~/pwnenv/bin/python -m lab.spby_remote --host 127.0.0.1 run "$1" 2>&1); }

echo "════════════════════════════════════════════════════════════════"
echo " 1/6  build"
echo "════════════════════════════════════════════════════════════════"
BUILDLOG=$(mktemp -t cowtest_build)
( cd "$SRC" && xcodebuild -project SPBYHelper.xcodeproj -scheme SPBYHelper \
    -configuration Release -derivedDataPath dd_heap -allowProvisioningUpdates build >"$BUILDLOG" 2>&1 )
if ! grep -q "BUILD SUCCEEDED" "$BUILDLOG"; then
  echo "!! BUILD FAILED — the actual errors:"
  echo "─────────────────────────────────────────────────────────────"
  grep -E "error:" "$BUILDLOG" | sed 's/^/   /' | head -25
  echo "─────────────────────────────────────────────────────────────"
  echo "   ($(grep -c 'error:' "$BUILDLOG" | tr -d ' ') error lines; full log: $BUILDLOG)"
  exit 1
fi
echo "   BUILD SUCCEEDED"
if [ ! -f "$APP/VTDraw" ]; then
  echo "!! build reported success but no binary at $APP"
  exit 1
fi
NEWEST_OBJ=$(find "$SRC/dd_heap/Build/Intermediates.noindex" -name "NECPProbe.o" -newermt "-15 minutes" 2>/dev/null | head -1)
ls -l "$APP/VTDraw" | awk '{print "   binary:", $6, $7, $8}'
[ -n "$NEWEST_OBJ" ] && echo "   NECPProbe.o is freshly built (this build included cowtest)" \
                     || echo "   NOTE: NECPProbe.o is NOT fresh — did this build actually recompile?"

echo
echo "════════════════════════════════════════════════════════════════"
echo " 2/6  install"
echo "════════════════════════════════════════════════════════════════"
ideviceinstaller -u "$UDID" install "$APP" 2>&1 | tail -3

echo
echo "════════════════════════════════════════════════════════════════"
echo " 3/6  launch"
echo "════════════════════════════════════════════════════════════════"
xcrun devicectl device process launch --device "$UDID" com.sptm-lab.SPBYHelper2 -- -startHelper 2>&1 | tail -3
sleep 6
echo "   ssh bridge check:"
( nc -z 127.0.0.1 2224 && echo "   port 2224 open" ) 2>/dev/null || {
  echo "   port 2224 closed — start the bridge, then re-run from step 4:"
  echo "     iproxy 2224 2224 -u $UDID &"
  echo "   (needs the phone connected + trusted; also restart it after any reboot)"
}

echo
echo "════════════════════════════════════════════════════════════════"
echo " 4/6  baseline counters"
echo "════════════════════════════════════════════════════════════════"
RUN "sysctl vm.copied_on_read"
RUN "sysctl vm.copied_on_read_kernel_map"
RUN "sysctl vm.copied_on_read_platform_map"

echo
echo "════════════════════════════════════════════════════════════════"
echo " 5/6  the experiment  (cowtest)"
echo "════════════════════════════════════════════════════════════════"
RUN "cowtest"

echo
echo "════════════════════════════════════════════════════════════════"
echo " 6/6  counters after (independent re-read)"
echo "════════════════════════════════════════════════════════════════"
RUN "sysctl vm.copied_on_read"
RUN "sysctl vm.copied_on_read_kernel_map"
RUN "sysctl vm.copied_on_read_platform_map"

echo
echo "════════════════════════════════════════════════════════════════"
echo " HOW TO READ THIS"
echo "════════════════════════════════════════════════════════════════"
cat <<'EOT'
 * "unknown oid" on the counters  -> the sysctl is unreadable from the app; the
   instrument is unusable and we fall back to the kernel-map invariant in the binary.
 * kernel_map delta = 0 while copied_on_read delta > 0
       -> copy-on-read happened, but NOT via the kernel map: the IOSurface path did
          not produce a kernel-pmap fault. The consumer is reachable but the fault
          does not resolve the way the bug needs. Lead weakens.
 * kernel_map delta > 0
       -> the kernel-context copy-on-read path IS reachable from this app path.
          Then the code-signed variant is worth building: same call, but with the OOL
          region pointing at our own mapped code-signed image, which on 27.0.1 takes
          the early exit and should make the copy NOT happen (delta 0 where 27.2
          would show > 0). That difference is the vulnerability.
 * IOSurface probe line reports kr=0xe00002c1 (not privileged)
       -> an entitlement gate we have not accounted for; report it and stop.
EOT
