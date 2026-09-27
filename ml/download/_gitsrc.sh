#!/usr/bin/env bash
# usage: _gitsrc.sh SOURCE REPO_URL  -> shallow clone into data/raw/SOURCE/repo
source "$(dirname "$0")/_common.sh"; S="$1"; REPO="$2"; D="$RAW/$S"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"; shallow_clone "$REPO" "$D/repo" || exit 1
(cd "$D/repo" && git rev-parse HEAD > "$D/.commit")
log "images: $(count_images "$D/repo") commit $(cat "$D/.commit")"; mark_done $S
