#!/usr/bin/env bash
# Cornell NLB (OSF p67rz, files on the node's Google Drive add-on).
# Handheld: full images_handheld.tar.gz (~10.2 GB) + annotations_handheld.csv.
# Boom: annotations_boom.csv + first 300 boom images with no lesion annotations (streamed, not full tarball).
# Drone: not downloaded.
source "$(dirname "$0")/_common.sh"; S=cornell_nlb; D="$RAW/$S"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D/annotations" "$D/handheld" "$D/boom_background"
fetch https://osf.io/download/j9hup/ "$D/annotations/annotations_handheld.csv" || exit 1
fetch https://osf.io/download/j9xba/ "$D/annotations/annotations_boom.csv" || exit 1
fetch https://osf.io/download/av7dj/ "$D/lesionCount_v2.1_dataNote.txt"
# boom subset (small, run first)
python3 "$(dirname "$0")/cornell_boom_subset.py" "$D/annotations/annotations_boom.csv" "$D/boom_background" 300 || exit 1
# handheld
if [ ! -f "$D/handheld/.extracted" ]; then
  fetch https://files.osf.io/v1/resources/p67rz/providers/googledrive/Images/images_handheld.tar.gz "$D/images_handheld.tar.gz" || exit 1
  tar -xzf "$D/images_handheld.tar.gz" -C "$D/handheld" || { log "tar failed"; exit 1; }
  touch "$D/handheld/.extracted"; rm -f "$D/images_handheld.tar.gz"
fi
log "handheld images: $(count_images "$D/handheld")  boom_background: $(count_images "$D/boom_background")"
mark_done $S
