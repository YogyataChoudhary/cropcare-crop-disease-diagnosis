#!/usr/bin/env bash
# Shabrina potato leaf (Mendeley ptz377bwb8 v1). All 7 class folders (0.75 GB).
source "$(dirname "$0")/_common.sh"; S=shabrina; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" shabrina ptz377bwb8 1 || exit 1
log "images: $(count_images "$D")"; mark_done $S
