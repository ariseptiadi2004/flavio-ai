@echo off
title GoFood Scraper API
color 0A

echo.
echo  ================================================
echo    GoFood Scraper API - Backend Launcher
echo  ================================================
echo.

REM ── 1. Check .env ───────────────────────────────
if not exist .env (
    echo  [SETUP] .env not found. Copying from .env.example...
    copy .env.example .env >nul
    echo  [OK]    .env created. Edit it if needed, then run again.
    echo.
    pause
    exit /b 0
)
echo  [OK] .env found.

REM ── 2. Install / update dependencies ────────────
echo  [..] Installing dependencies...
pip install -r requirements.txt -q --disable-pip-version-check
if errorlevel 1 (
    echo  [ERR] pip install failed. Check your Python installation.
    pause
    exit /b 1
)
echo  [OK] Dependencies ready.

REM ── 3. Start server ──────────────────────────────
echo.
echo  [..] Starting FastAPI server at http://localhost:8000
echo       - API Docs  : http://localhost:8000/docs
echo       - Health    : http://localhost:8000/health
echo       - Stats     : http://localhost:8000/stats
echo.
echo  Press Ctrl+C to stop.
echo  ================================================
echo.

uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
