#!/bin/sh
# bounddelta_run.sh <new_build_path> <tag>
# Runs the app-openable kext sweep from the 23E254 target to one newer build.
set -e
cd /path/to/sptm-lab
O=lab/kc/23E254/23E254__iPhone17,5/kernelcache.release.iPhone17,5
N="$1"
TAG="$2"
~/.local/bin/true 2>/dev/null || true
/Users/USER/pwnenv/bin/python lab/kc/bounddelta_sweep.py "$O" "$N" \
  $(/usr/bin/tr '\n' ' ' < /tmp/bd_kexts.txt) \
  --json "/tmp/bd_${TAG}.json" > "/tmp/bd_${TAG}.txt" 2>&1
echo "done $TAG"
