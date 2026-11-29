@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
echo === Tạo môi trường riêng .venv-vieneu cho baseline VieNeu-TTS (chạy CPU) ===
py -3.11 -m venv .venv-vieneu || (pause & exit /b 1)
call .venv-vieneu\Scripts\activate.bat
python -m pip install -U pip
python -m pip install vieneu soundfile numpy || (pause & exit /b 1)
echo Xong. Chạy tiếp run_vieneu.bat
pause
