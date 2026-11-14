@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
:loop
python main.py run
echo [%date% %time%] Bot stopped - restarting in 30 seconds...
timeout /t 30 /nobreak >nul
goto loop
