@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv-vieneu\Scripts\activate.bat
echo === Sinh audio baseline VieNeu-TTS cho cùng 42 câu ===
python eval\baseline_vieneu.py || (pause & exit /b 1)
echo.
echo Xong. Chạy lại bước [2/3] để chấm CER/WER cho cả VieNeu:
echo     .venv\Scripts\python eval\eval_intelligibility.py
pause
