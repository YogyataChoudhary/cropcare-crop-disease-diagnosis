#!/usr/bin/env bash
# Shared helpers for CropCare dataset downloads. Source this file.
set -uo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)"
RAW="$ROOT/data/raw"
LOGS="$RAW/_logs"
mkdir -p "$LOGS"
log() { echo "[$(date '+%F %T')] $*"; }
# fetch URL DEST : resumable download (curl -C -), retries, writes DEST atomically via DEST.part
fetch() {
  local url="$1" dest="$2"
  if [ -s "$dest" ]; then log "skip (exists) $dest"; return 0; fi
  mkdir -p "$(dirname "$dest")"
  local n=0
  until curl -fL --retry 5 --retry-delay 5 --connect-timeout 30 -C - -sS -o "$dest.part" "$url"; do
    n=$((n+1)); [ $n -ge 5 ] && { log "FAILED $url"; return 1; }
    log "retry $n $url"; sleep 10
  done
  mv "$dest.part" "$dest"; log "ok $dest ($(du -h "$dest" | cut -f1))"
}
# md5 check: md5ok FILE HEX
md5ok() { [ "$(md5 -q "$1" 2>/dev/null || md5sum "$1" | cut -d' ' -f1)" = "$2" ]; }
count_images() { find "$1" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.bmp' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.webp' \) 2>/dev/null | wc -l | tr -d ' '; }
done_marker() { echo "$RAW/$1/.done"; }
is_done() { [ -f "$(done_marker "$1")" ]; }
mark_done() { date '+%F %T' > "$(done_marker "$1")"; log "DONE $1"; }
# shallow git clone (resumable: re-running fetches into existing repo)
shallow_clone() {
  local repo="$1" dest="$2"
  if [ -d "$dest/.git" ]; then (cd "$dest" && git fetch --depth 1 origin && git reset --hard FETCH_HEAD); else git clone --depth 1 "$repo" "$dest"; fi
}
