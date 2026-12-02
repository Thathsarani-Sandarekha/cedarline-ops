@echo off
setlocal
cd /d "%~dp0.."
echo [1/4] Starting local database and API...
docker compose up -d --build db api
if errorlevel 1 goto :fail
echo [2/4] Applying database migrations...
docker compose exec -T api alembic upgrade head
if errorlevel 1 goto :fail
echo [3/4] Loading entirely synthetic portfolio data...
docker compose exec -T api python -m app.seed
if errorlevel 1 goto :fail
echo [4/4] Starting operations dashboard...
docker compose up -d --build web
if errorlevel 1 goto :fail
echo.
echo Cedarline Ops: http://localhost:3000
echo Backend docs:  http://localhost:8000/docs
echo No autonomous agents or live messages are enabled.
exit /b 0
:fail
echo Startup stopped. Check Docker Desktop, service logs, and the README.
exit /b 1
