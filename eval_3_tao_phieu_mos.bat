@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv\Scripts\activate.bat
echo === Tạo phiếu chấm MOS ẩn danh từ audio đã sinh ===
python eval\mos\make_mos_set.py || (pause & exit /b 1)
echo.
echo Gửi file eval\mos\mos_cham_diem.html cho người chấm. KHÔNG gửi eval\mos\key.csv
echo Nhận lại các file mos_*.csv, chép vào eval\mos\ratings\ rồi chạy eval_4_tinh_mos.bat
pause
