@echo off
chcp 65001 >nul
title MindSpace AI - Chrome Bridge (Port 9222)
cd /d "%~dp0"
echo ====================================================
echo   MindSpace AI - Live Chrome Bridge (Real Desktop)
echo ====================================================
echo.
python -u "%~dp0runner_client\mindspace_runner.py"
pause
