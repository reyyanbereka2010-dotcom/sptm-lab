#!/bin/sh
# Verify the supplied SPTM inputs by SHA-256 and file type.
# Reads bytes only. Never executes an input.
# Accepts the supplied "(1)" filenames and the cleaner names.
set -eu

cd "$(dirname "$0")/.."

if command -v shasum >/dev/null 2>&1; then
  sha256() { shasum -a 256 "$1" | awk '{print $1}'; }
else
  sha256() { sha256sum "$1" | awk '{print $1}'; }
fi

status=0

check() {
  label=$1
  expected=$2
  shift 2
  found=""
  for candidate in "$@"; do
    if [ -f "$candidate" ]; then
      found=$candidate
      break
    fi
  done
  if [ -z "$found" ]; then
    echo "MISSING $label (tried: $*)"
    status=1
    return
  fi
  actual=$(sha256 "$found")
  if [ "$actual" = "$expected" ]; then
    echo "OK $label $found"
  else
    echo "FAIL $label $found"
    echo "  expected $expected"
    echo "  actual   $actual"
    status=1
  fi
}

check_type() {
  label=$1
  pattern=$2
  shift 2
  found=""
  for candidate in "$@"; do
    if [ -f "$candidate" ]; then
      found=$candidate
      break
    fi
  done
  if [ -z "$found" ]; then
    echo "MISSING type $label"
    status=1
    return
  fi
  magic=$(od -An -c -N 4 "$found" | tr -d ' ')
  if printf '%s' "$magic" | grep -q "$pattern"; then
    echo "OK type $label $found"
  else
    echo "FAIL type $label $found (magic $magic)"
    status=1
  fi
}

check "SPTM 27.0.1 bin" \
  92f1f932d0a5bc8b2c47c2b7764f319f9575a04ccb387cc70c3a4d28a2f196e8 \
  "sptm_27.0.1 (1).bin" "sptm_27.0.1.bin"

check "SPTM 27.2 IM4P" \
  095ac8eb13826be63923338aade9f8093038b5eff6e2d46b37c74e0b7e1a9bf3 \
  "sptm_27.2 (1).im4p" "sptm_27.2.im4p"

check "SPTM 27.2 bin" \
  6286607ca0b2d24e7c4f7b3cc0e3e7382df508250c2d1226f973289056640359 \
  "sptm_27.2 (1).bin" "sptm_27.2.bin"

# Mach-O 64-bit little-endian magic (cf fa ed fe), as od octal escapes.
check_type "SPTM 27.0.1 Mach-O" "317372355376" "sptm_27.0.1 (1).bin" "sptm_27.0.1.bin"
check_type "SPTM 27.2 Mach-O" "317372355376" "sptm_27.2 (1).bin" "sptm_27.2.bin"

exit "$status"
