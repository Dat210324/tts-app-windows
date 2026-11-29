@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv\Scripts\activate.bat
python eval\mos\compute_mos.py
echo.
echo Kết quả trong eval\results\mos_table.md
pause
