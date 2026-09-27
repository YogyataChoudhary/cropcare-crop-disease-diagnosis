#!/usr/bin/env bash
# PlantVillage (github spMohanty/PlantVillage-Dataset): sparse, blobless, depth-1 checkout of
# raw/color and raw/segmented, restricted to Tomato, Potato and Corn class folders.
source "$(dirname "$0")/_common.sh"; S=plantvillage; D="$RAW/$S"; R="$D/repo"
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
if [ ! -d "$R/.git" ]; then
  git clone --filter=blob:none --depth 1 --no-checkout https://github.com/spMohanty/PlantVillage-Dataset.git "$R" || exit 1
fi
cd "$R"
git sparse-checkout init --no-cone
cat > .git/info/sparse-checkout <<'SP'
/raw/color/Tomato*/
/raw/color/Potato*/
/raw/color/Corn*/
/raw/segmented/Tomato*/
/raw/segmented/Potato*/
/raw/segmented/Corn*/
SP
n=0; until git checkout -f HEAD 2>&1 | tail -3; git diff --quiet HEAD 2>/dev/null && [ -d raw/color ]; do
  n=$((n+1)); [ $n -ge 5 ] && { log "checkout failed"; exit 1; }; log "retry checkout $n"; sleep 10; done
git rev-parse HEAD > "$D/.commit"
for sub in color segmented; do for c in raw/$sub/*/; do echo "$(count_images "$c") $c"; done; done
log "color: $(count_images raw/color) segmented: $(count_images raw/segmented)"
mark_done $S
