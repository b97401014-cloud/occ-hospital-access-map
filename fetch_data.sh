#!/usr/bin/env bash
# 下載人口與界線原始資料到 data/。
# 用法：bash fetch_data.sh [民國年月，例如 11511]
# 換月份時，build_density_map.py 的 YM 也要一起改。
set -euo pipefail
YM="${1:-11511}"
cd "$(dirname "$0")"
mkdir -p data
# 內政部戶政司 開放資料 ODRP014：村里戶數、單一年齡人口數
for p in 1 2 3 4; do
  curl -sfL "https://www.ris.gov.tw/rs-opendata/api/v1/datastore/ODRP014/${YM}?page=${p}" -o "data/ris_ODRP014_${YM}_p${p}.json"
  sleep 1
done
# 鄉鎮市區界線（內政部國土測繪中心，taiwan-atlas 打包的 TopoJSON）
[ -f data/towns-10t.json ] || curl -sfL "https://cdn.jsdelivr.net/npm/taiwan-atlas@2021.9.20/towns-10t.json" -o data/towns-10t.json
echo "done: data/ris_ODRP014_${YM}_p1..4.json"
