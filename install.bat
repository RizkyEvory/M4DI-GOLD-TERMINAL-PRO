@echo off
setlocal enabledelayedexpansion
title M4DI~UciH4 GOLD TERMINAL PRO — Installer

echo ============================================================================
echo   M4DI~UciH4 GOLD TERMINAL PRO v1.0.0 — Windows 11 Installation
echo ============================================================================
cd /d "%~dp0"

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo [INFO] Created .env from .env.example (edit .env or configure keys in Settings UI)
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/4] Creating Python virtual environment...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Failed to create Python virtual environment. Ensure Python 3.11+ is installed.
        pause
        exit /b 1
    )
)

echo [2/4] Installing backend Python dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install --no-binary sqlalchemy -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Backend dependency installation failed.
    pause
    exit /b 1
)

echo [3/4] Running database migrations and initializing SQLite...
".venv\Scripts\python.exe" -m alembic upgrade head
if errorlevel 1 (
    echo [WARN] Alembic upgrade skipped or failed; falling back to metadata init...
)
".venv\Scripts\python.exe" -c "from backend.app.database.session import init_db, SessionLocal; from backend.app.database.seed import seed_reference_data; init_db(); db = SessionLocal(); seed_reference_data(db); db.close()"

echo [4/4] Installing frontend dependencies and building production bundle...
pushd frontend
call npm install
if errorlevel 1 (
    echo [ERROR] npm install failed. Ensure Node.js 18+ is installed.
    popd
    pause
    exit /b 1
)
call npm run build
if errorlevel 1 (
    echo [ERROR] Frontend production build failed.
    popd
    pause
    exit /b 1
)
popd

echo.
echo [SUCCESS] M4DI~UciH4 GOLD TERMINAL PRO installed cleanly!
echo Run start.bat to launch the terminal at http://127.0.0.1:8000
pause
