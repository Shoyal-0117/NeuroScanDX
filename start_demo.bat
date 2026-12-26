@echo off
rem Starts the whole demo on Windows: double-click this file, or type .\start_demo.bat
rem It opens one window for the API and one for the web page. Close both windows to stop.
title NeuroScanDX starter
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Python is not set up in this folder. Run scripts\setup_windows.sh first.
    goto failed
)
if not exist "models\classifier\weights\best_model_robust.pt" (
    echo The trained classifier is missing: models\classifier\weights\best_model_robust.pt
    goto failed
)
if not exist "models\segmenter\weights\best_unet.pt" (
    echo The trained U-Net is missing: models\segmenter\weights\best_unet.pt
    goto failed
)
where npm.cmd >nul 2>nul
if errorlevel 1 (
    echo Node.js is missing. Install it from https://nodejs.org and try again.
    goto failed
)

curl -s -o nul http://localhost:8000/health
if not errorlevel 1 (
    echo The API is already running.
) else (
    echo Starting the API. Loading the models takes up to a minute.
    rem Also listens for the simulated MRI machine, on this computer only.
    set DICOM_PORT=11112
    set DICOM_HOST=127.0.0.1
    start "NeuroScanDX API" cmd /k ".venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000"
)

curl -s -o nul http://localhost:5173
if not errorlevel 1 (
    echo The web page is already running.
) else (
    echo Starting the web page.
    if not exist "frontend\node_modules" (
        echo Installing the page's packages first. This needs internet, once.
        call npm.cmd --prefix frontend ci
    )
    start "NeuroScanDX page" /d frontend cmd /k "npm.cmd run dev -- --port 5173 --strictPort"
)

set /a tries=0
:wait
curl -s -f -o nul http://localhost:8000/health && curl -s -o nul http://localhost:5173 && goto ready
set /a tries+=1
if %tries% geq 60 (
    echo The demo did not start within two minutes. Read the last lines in the other two windows.
    goto failed
)
ping -n 3 127.0.0.1 >nul
goto wait

:ready
echo.
echo Ready. Opening http://localhost:5173
echo To stop the demo, close its two windows: "NeuroScanDX API" and the one that says VITE.
if not "%1"=="--no-browser" start "" http://localhost:5173
exit /b 0

:failed
echo.
if not "%1"=="--no-browser" pause
exit /b 1
