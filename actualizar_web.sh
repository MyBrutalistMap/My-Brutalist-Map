#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"

python3 -c "import openpyxl" >/dev/null 2>&1 || python3 -m pip install -r requirements.txt
python3 tools/export_buildings.py \
  --input private/Control_def.xlsx \
  --output assets/data/buildings-data.js \
  --site-root .

printf '%s\n' "Website updated successfully."
