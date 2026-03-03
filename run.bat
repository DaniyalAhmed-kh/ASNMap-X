@echo off
echo ASNMap-X - Visual Attack Surface Mapper
echo ========================================
cd /d "%~dp0"
echo [*] Installing Python dependencies...
pip install -r backend\requirements.txt -q
echo [*] Starting server on http://localhost:5000
python backend\app.py
pause
