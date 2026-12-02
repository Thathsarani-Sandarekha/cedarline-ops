@echo off
REM Local backend for Cedarline Ops - no Docker
cd /d "%~dp0..\backend"
call conda activate docmind_env
python -m app.upgrade_local
python -m uvicorn app.main:app --reload --port 8000
