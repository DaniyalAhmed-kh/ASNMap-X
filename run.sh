#!/bin/bash
echo "⬡ ASNMap-X — Visual Attack Surface Mapper"
echo "==========================================="
cd "$(dirname "$0")"
echo "[*] Installing Python dependencies..."
pip install -r backend/requirements.txt -q
echo "[*] Starting server on http://localhost:5000"
python3 backend/app.py
