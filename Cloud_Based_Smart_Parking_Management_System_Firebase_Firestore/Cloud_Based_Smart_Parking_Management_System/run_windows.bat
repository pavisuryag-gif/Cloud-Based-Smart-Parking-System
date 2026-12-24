@echo off
setlocal
title Cloud-Based Smart Parking Management System - Firebase Firestore
cd /d "%~dp0"
echo ==============================================
echo Cloud-Based Smart Parking Management System
echo Firebase Cloud Firestore edition
echo ==============================================
if not exist "serviceAccountKey.json" if "%FIREBASE_CREDENTIALS%"=="" (
  echo.
  echo Firebase service-account file is missing.
  echo 1. Open Firebase Console - Project settings - Service accounts.
  echo 2. Generate a new private key and download the JSON file.
  echo 3. Copy it into this project folder and rename it serviceAccountKey.json.
  echo 4. Keep this file private and do not upload it publicly.
  echo.
  pause
  exit /b 1
)
where py >nul 2>nul
if errorlevel 1 (
  echo Python launcher not found. Install Python 3.10+ and enable Add Python to PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
  py -3 -m venv .venv
  if errorlevel 1 goto error
)
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if errorlevel 1 goto error
echo.
echo Starting Flask. The first run creates demo slots and accounts in Firestore if absent.
echo Open http://127.0.0.1:5000 in your browser.
echo Demo admin: admin / Admin@123
echo Demo user:  demo / User@123
echo Change demo passwords and SECRET_KEY before deployment.
python app.py
pause
exit /b 0
:error
echo Setup failed. Read the error above and check README.md.
pause
exit /b 1
