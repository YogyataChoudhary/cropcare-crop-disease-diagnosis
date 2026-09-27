#!/usr/bin/env bash
# Taiwan tomato leaves (Mendeley ngdgg79rzb v1): taiwan.7z (48 MB, kept as downloaded); only the powdery mildew folder is extracted (sample/fixture only).
source "$(dirname "$0")/_common.sh"; S=taiwan_tomato; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley.py" taiwan_tomato ngdgg79rzb 1 --include "taiwan\.7z$" || exit 1
tar -tf "$D/taiwan.7z" | grep -i powder | head -3
tar -xf "$D/taiwan.7z" -C "$D" --include "*owdery*" || { log "7z extract failed (bsdtar)"; exit 1; }
[ "$(count_images "$D")" -gt 0 ] || { log "no powdery mildew files found in 7z"; tar -tf "$D/taiwan.7z" | cut -d/ -f1-3 | sort -u | head -40; exit 1; }
log "images: $(count_images "$D")"; mark_done $S
