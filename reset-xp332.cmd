@echo off
chcp 65001 >nul
cd /d "%~dp0"
python xp332_reset.py %*
echo.
pause
