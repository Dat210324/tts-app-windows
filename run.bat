@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv\Scripts\activate.bat
set OPEN_BROWSER=1
echo Đang khởi động (lần đầu sẽ tải mô hình, có thể mất vài phút)...
python -m uvicorn app:app --host 127.0.0.1 --port 8000
pause
