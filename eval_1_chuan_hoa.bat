@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv\Scripts\activate.bat
echo === Đánh giá module chuẩn hoá trên bộ test (chạy CPU, vài giây) ===
python eval\eval_normalization.py
echo.
echo Kết quả trong eval\results\normalization_table.md
pause
