@echo off
cd /d "%~dp0"
python -m uvicorn service:app --host 127.0.0.1 --port 8776
pause
