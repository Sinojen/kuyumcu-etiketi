#!/usr/bin/env bash
# Kuyumcu Etiketi — macOS / Linux launcher
set -e
cd "$(dirname "$0")"
pip install -r requirements.txt -q
if [ ! -f printer_config.json ]; then
  cp printer_config.example.json printer_config.json
fi
echo "Kuyumcu Etiketi starting..."
( sleep 2 && xdg-open "http://127.0.0.1:5000" 2>/dev/null || open "http://127.0.0.1:5000" 2>/dev/null ) &
python app.py
