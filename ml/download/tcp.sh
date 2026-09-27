#!/usr/bin/env bash
# TCP Tomato-Chilli-Papaya (Mendeley m4m6j2tjfj v2). From 'TCP (Fruit and Leaf Crops-Disease) Dataset.zip' extract only the 3 'Tomato ...' leaf folders. The 1.8 GB second zip is not used.
source "$(dirname "$0")/_common.sh"; S=tcp; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" tcp m4m6j2tjfj 2 --url https://data.mendeley.com/public-files/datasets/m4m6j2tjfj/files/77889318-e1af-40e7-9be2-a674a4d6efde/file_downloaded --include "/Tomato (healthy leaf|septoria leaf spot|verticulium wilt)/" || exit 1
log "images: $(count_images "$D")"; mark_done $S
