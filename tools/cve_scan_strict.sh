#!/bin/bash
# Strict CVE corpus scan — fixes the bare-6-digit substring false-positive problem.
#
# Usage:
#   tools/cve_scan_strict.sh [--scope "<dirs>"] [--bare] <digits> [<digits> ...]
#
#   --scope "<dirs>"   space-separated roots to scan (default: "results reports docs")
#   --bare             also print the "middle tier": loose-only TEXT files (not
#                      telemetry) with their matching lines, for manual review.
#
# Examples:
#   tools/cve_scan_strict.sh 112516 112698 112501 112624
#   tools/cve_scan_strict.sh --scope "results reports docs 'kern rw' research_notes" --bare 112516
#
# Why: `grep -rl "112516"` matches hex/decimal dumps, .ips telemetry counters, float
# timestamps and 64-bit addresses. On this repo that yields 887-1847 files per 6-digit
# number, of which >99.4% are noise. The only sound coverage test is the full CVE
# identifier (CVE-YYYY-<digits>) with a digit boundary. Never report a bare-digit
# count as coverage; use --bare only as a review queue for un-prefixed mentions.
set -u

RG="${RG:-$(command -v rg || true)}"
if [ -z "$RG" ]; then
  for c in /opt/homebrew/bin/rg /usr/local/bin/rg "$HOME/.hermes/tools/ripgrep-15.2.0-darwin-arm64/rg"; do
    [ -x "$c" ] && RG="$c" && break
  done
fi
if [ -z "$RG" ]; then
  echo "ERROR: ripgrep (rg) not found. Install: brew install ripgrep" >&2
  exit 2
fi

SCOPE="results reports docs"
BARE=0
args=()
while [ "$#" -gt 0 ]; do
  case "$1" in
    --scope) SCOPE="$2"; shift 2 ;;
    --bare)  BARE=1; shift ;;
    *) args+=("$1"); shift ;;
  esac
done
if [ "${#args[@]}" -eq 0 ]; then
  echo "usage: $0 [--scope \"<dirs>\"] [--bare] <digits> [more digits...]" >&2
  exit 2
fi

# Reviewable text extensions for the --bare queue (telemetry/binary excluded).
TEXT_RE='\.(md|txt|json|jsonl|ndjson|log|out|csv|tsv|html|htm|py|sh|c|h|m|mm|swift|d|rc|plist|yml|yaml|toml|xml|diff|patch|strings|cfg|conf)$'

echo "# scope: $SCOPE"
echo "# tool : $RG"
echo
for n in "${args[@]}"; do
  strict="$("$RG" -l --no-messages -uuu -a "CVE-2026-${n}\b" $SCOPE 2>/dev/null | sort)"
  echo "== CVE-2026-${n} =="
  echo "strict files: $(printf '%s\n' "$strict" | grep -c .)"
  printf '%s\n' "$strict" | grep . | sed 's/^/   /'
  if [ "$BARE" -eq 1 ]; then
    total=$("$RG" -l --no-messages -uuu -a -F "$n" $SCOPE 2>/dev/null | wc -l | tr -d ' ')
    echo "total files matching bare number (loose): $total"
    echo "loose-only reviewable text files (manual review — not coverage):"
    "$RG" -l --no-messages -uuu -a -F "$n" $SCOPE 2>/dev/null | sort | while IFS= read -r f; do
      [ -n "$f" ] || continue
      case "$f" in
        *".ips"|*".synced"|*".pcm"|*".bin"|*".pcap"|*".tgz"|*".gz"|*".pdf") continue ;;
      esac
      printf '%s\n' "$f" | grep -Eq "$TEXT_RE" || continue
      printf '%s\n' "$strict" | grep -Fqx "$f" && continue
      echo "   --- $f"
      "$RG" -n -a --no-messages -F "$n" "$f" 2>/dev/null | head -3 | cut -c1-160 | sed 's/^/       /'
    done
  fi
  echo
done
