#!/usr/bin/env bash
# Potato Disease Recognition (Mendeley pmbc875pr7 v1): Original Images.zip and Augmented Images.zip extracted (phase 1 dedup removes augmented copies).
source "$(dirname "$0")/_common.sh"; S=pdr_pmbc875pr7; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" pdr_pmbc875pr7 pmbc875pr7 1 --url https://data.mendeley.com/public-files/datasets/pmbc875pr7/files/02b7fe39-48a3-4c60-80ed-d38a944f51c0/file_downloaded --prefix "Original Images" || exit 1
python3 "$H/mendeley_zip.py" pdr_pmbc875pr7 pmbc875pr7 1 --url https://data.mendeley.com/public-files/datasets/pmbc875pr7/files/d8cbd3ef-f3c5-4a43-a834-6609b6f10fd5/file_downloaded --prefix "Augmented Images" || exit 1
log "images: $(count_images "$D")"; mark_done $S
