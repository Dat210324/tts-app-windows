@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo Cài thêm thư viện cho phần đánh giá (PhoWhisper, vẽ biểu đồ) vào .venv ...
call .venv\Scripts\activate.bat
python -m pip install -r requirements-eval.txt || (pause & exit /b 1)
echo Xong.
pause
