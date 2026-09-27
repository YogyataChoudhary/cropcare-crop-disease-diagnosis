#!/usr/bin/env bash
# PotatoCare (Mendeley 7vm7xskfg4 v1). Single zip, fully extracted.
source "$(dirname "$0")/_common.sh"; S=potatocare; D="$RAW/$S"; H="$(dirname "$0")"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
python3 "$H/mendeley_zip.py" potatocare 7vm7xskfg4 1 --unzip-nested || exit 1
log "images: $(count_images "$D")"; mark_done $S
