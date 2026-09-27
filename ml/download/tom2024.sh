#!/usr/bin/env bash
# TOM2024 (Mendeley 3d4yg89rtr v1). Category A (original, non-augmented), English folder names, maize and tomato folders only.
source "$(dirname "$0")/_common.sh"; S=tom2024; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" tom2024 3d4yg89rtr 1 --include "CATEGORY A/CATA-English/(maize|tomato)_" || exit 1
log "images: $(count_images "$D")"; mark_done $S
