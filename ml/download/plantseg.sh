#!/usr/bin/env bash
# PlantSeg (Zenodo record 17719108): single plantseg.zip.
source "$(dirname "$0")/_common.sh"; S=plantseg; D="$RAW/$S"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
URL=https://zenodo.org/api/records/17719108/files/plantseg.zip/content; MD5=9358a66dff88cdd15c4fe009763c40a3
fetch "$URL" "$D/plantseg.zip" || exit 1
md5ok "$D/plantseg.zip" $MD5 || { log "md5 mismatch; deleting"; rm -f "$D/plantseg.zip"; exit 1; }
unzip -q -o "$D/plantseg.zip" -d "$D" || exit 1
log "images: $(count_images "$D")"; rm -f "$D/plantseg.zip"; mark_done $S
