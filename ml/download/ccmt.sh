#!/usr/bin/env bash
# CCMT (Mendeley bwh3zbpkpv v1). Raw Data folder only, Maize and Tomato only. The augmented folder is never read: members are fetched selectively from the dataset zip via HTTP Range.
source "$(dirname "$0")/_common.sh"; S=ccmt; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" ccmt bwh3zbpkpv 1 --include "/Raw Data/CCMT Dataset/(Maize|Tomato)/" --exclude "Augmented" || exit 1
log "images: $(count_images "$D")"; mark_done $S
