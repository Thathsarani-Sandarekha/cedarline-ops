@echo off
REM Open a separate CMD window and start the Next.js frontend
cd /d "%~dp0..\frontend"
npm run dev
