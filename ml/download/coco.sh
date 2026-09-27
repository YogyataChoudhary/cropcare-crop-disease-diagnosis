#!/usr/bin/env bash
# COCO val2017 images + instances_val2017.json only.
source "$(dirname "$0")/_common.sh"; S=coco; D="$RAW/$S"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
fetch http://images.cocodataset.org/zips/val2017.zip "$D/val2017.zip" || exit 1
fetch http://images.cocodataset.org/annotations/annotations_trainval2017.zip "$D/annotations_trainval2017.zip" || exit 1
[ -d "$D/val2017" ] && [ "$(count_images "$D/val2017")" -ge 5000 ] || unzip -q -o "$D/val2017.zip" -d "$D" || exit 1
mkdir -p "$D/annotations"
unzip -q -o -j "$D/annotations_trainval2017.zip" annotations/instances_val2017.json -d "$D/annotations" || exit 1
n=$(count_images "$D/val2017"); log "val2017 images: $n"
[ "$n" -eq 5000 ] && [ -s "$D/annotations/instances_val2017.json" ] && { rm -f "$D"/*.zip; mark_done $S; }
