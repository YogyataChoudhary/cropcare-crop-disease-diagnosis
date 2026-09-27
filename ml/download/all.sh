#!/usr/bin/env bash
# Start every CropCare dataset download in the background (largest first), one log per source in
# data/raw/_logs/<source>.log and PIDs in data/raw/_logs/_pids.txt. Each script is resumable and
# exits immediately if data/raw/<source>/.done exists, so re-running this is safe.
# Usage: ml/download/all.sh [source ...]      status: ml/download/status.sh
H="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$H/../.." && pwd)"; L="$ROOT/data/raw/_logs"; mkdir -p "$L"
ALL="tanzania cornell_nlb plantvillage ccmt coco plantseg tom2024 shabrina tcp potatocare pdr_pmbc875pr7 plantdoc tomato_village faria taiwan_tomato"
: > "$L/_pids.txt"
for s in ${@:-$ALL}; do
  nohup "$H/$s.sh" >> "$L/$s.log" 2>&1 < /dev/null &
  echo "$s $!" | tee -a "$L/_pids.txt"
done
