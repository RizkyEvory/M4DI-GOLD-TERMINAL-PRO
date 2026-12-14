@echo off
setlocal
title M4DI~UciH4 GOLD TERMINAL PRO — Launcher

cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] Virtual environment missing. Please run install.bat first.
    pause
    exit /b 1
)

if not exist "frontend\dist\index.html" (
    echo [INFO] Production frontend bundle missing. Building now...
    pushd frontend
    call npm run build
    popd
)

echo ============================================================================
echo   Starting M4DI~UciH4 GOLD TERMINAL PRO on http://127.0.0.1:8000
echo   Security: Bound strictly to localhost (127.0.0.1)
echo ============================================================================

start "" "http://127.0.0.1:8000"
".venv\Scripts\python.exe" -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
