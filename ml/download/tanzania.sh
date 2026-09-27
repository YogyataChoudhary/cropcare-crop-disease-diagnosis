#!/usr/bin/env bash
# Irish Potato Tanzania (Zenodo 17553016). Zips are per class (HEALTHY_n, EARLYBLT_n, LATEBLT_n).
# Download ONE zip at a time, extract to data/raw/tanzania/<CLASS>/<ZIP>/, delete the zip,
# and stop pulling zips for a class once it has >= TARGET images extracted.
source "$(dirname "$0")/_common.sh"; S=tanzania; D="$RAW/$S"; TARGET=${TARGET:-2000}
is_done $S && { log "already done"; exit 0; }
mkdir -p "$D"
API=https://zenodo.org/api/records/17553016
curl -fsSL --retry 5 "$API" -o "$D/.record.json" || { log "cannot read record"; exit 1; }
# zip list sorted by class then index: KEY MD5
LIST=$(python3 - "$D/.record.json" <<'PY'
import json,sys,re
d=json.load(open(sys.argv[1]))
fs=[(f['key'],f['checksum'].split(':')[1]) for f in d['files'] if f['key'].endswith('.zip')]
def k(x):
    m=re.match(r'([A-Z]+)_(\d+)\.zip',x[0]); return (m.group(1),int(m.group(2)))
for key,md5 in sorted(fs,key=k): print(key,md5)
PY
)
# Round-robin across classes (one zip per class per round) so a partial download stays balanced.
while :; do
  progress=0
  for CLS in EARLYBLT LATEBLT HEALTHY; do
    n=$(count_images "$D/$CLS"); log "$CLS has $n images"
    [ "$n" -ge "$TARGET" ] && continue
    read -r KEY MD5 <<< "$(while read -r K M; do case "$K" in ${CLS}_*) [ -f "$D/$CLS/${K%.zip}/.extracted" ] || { echo "$K $M"; break; };; esac; done <<< "$LIST")"
    [ -z "$KEY" ] && continue
    Z="${KEY%.zip}"; OUT="$D/$CLS/$Z"
    fetch "$API/files/$KEY/content" "$D/$KEY" || exit 1
    if ! md5ok "$D/$KEY" "$MD5"; then log "md5 mismatch $KEY; deleting, rerun to retry"; rm -f "$D/$KEY"; exit 1; fi
    mkdir -p "$OUT"; unzip -q -o "$D/$KEY" -d "$OUT" -x '__MACOSX/*' || { log "unzip failed $KEY"; exit 1; }
    touch "$OUT/.extracted"; rm -f "$D/$KEY"; progress=1
  done
  [ $progress = 0 ] && break
done
for CLS in EARLYBLT LATEBLT HEALTHY; do log "$CLS final count: $(count_images "$D/$CLS")"; done
ok=1; for CLS in EARLYBLT LATEBLT HEALTHY; do [ "$(count_images "$D/$CLS")" -ge "$TARGET" ] || ok=0; done
[ $ok = 1 ] && mark_done $S || log "some class below $TARGET after all zips"
