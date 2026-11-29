@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === [1/4] Tạo môi trường ảo Python 3.11 ===
py -3.11 -m venv .venv || (echo Không tìm thấy Python 3.11. Cài bằng lệnh: winget install Python.Python.3.11 & pause & exit /b 1)
call .venv\Scripts\activate.bat
python -m pip install -U pip

echo === [2/4] Cài PyTorch CUDA 12.6 ===
python -m pip install torch==2.8.0 torchaudio==2.8.0 --index-url https://download.pytorch.org/whl/cu126 || (pause & exit /b 1)

echo === [3/4] Cài các thư viện còn lại ===
python -m pip install -r requirements.txt || (pause & exit /b 1)

echo === [4/4] Kiểm tra GPU ===
python check_gpu.py
echo.
echo Xong! Tiếp theo: đặt audio mẫu vào refs\ rồi chạy prepare.bat, sau đó run.bat
pause
