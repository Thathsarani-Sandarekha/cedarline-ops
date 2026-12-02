@echo off
cd /d "%~dp0..\backend"
echo Local-only Cedarline worker. Keep this terminal open. Stop with Ctrl+C.
python -m app.worker --loop
