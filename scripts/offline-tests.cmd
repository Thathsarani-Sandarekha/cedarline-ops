@echo off
REM Tests always use scripted mode and do not call Groq
cd /d "%~dp0..\backend"
call conda activate docmind_env
set "REASONING_MODE=scripted"
python -m pytest -q
python -m evals.run_offline_comparison
