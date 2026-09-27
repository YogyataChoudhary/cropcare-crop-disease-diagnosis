#!/usr/bin/env bash
# Show per-source status: done marker, running pid, image count, size, last log line.
H="$(cd "$(dirname "$0")" && pwd)"; ROOT="$(cd "$H/../.." && pwd)"; RAW="$ROOT/data/raw"; L="$RAW/_logs"
for s in tanzania cornell_nlb plantvillage ccmt coco plantseg tom2024 shabrina tcp potatocare pdr_pmbc875pr7 plantdoc tomato_village faria taiwan_tomato; do
  pid=$(awk -v s=$s '$1==s{p=$2} END{print p}' "$L/_pids.txt" 2>/dev/null)
  st=pending; [ -f "$RAW/$s/.done" ] && st=DONE || { [ -n "$pid" ] && kill -0 "$pid" 2>/dev/null && st="running($pid)" || st="stopped"; }
  n=$(find "$RAW/$s" -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' -o -iname '*.bmp' -o -iname '*.tif' -o -iname '*.tiff' -o -iname '*.webp' \) 2>/dev/null | wc -l | tr -d ' ')
  sz=$(du -sh "$RAW/$s" 2>/dev/null | cut -f1)
  printf "%-15s %-16s %7s imgs %6s  | %s\n" "$s" "$st" "$n" "$sz" "$(tail -1 "$L/$s.log" 2>/dev/null | cut -c1-90)"
done
