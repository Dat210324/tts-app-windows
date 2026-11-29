@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
call .venv\Scripts\activate.bat
echo === [1/3] Sinh audio OmniVoice cho 42 câu, có và không chuẩn hoá (khá lâu) ===
python eval\synth_omnivoice.py || (pause & exit /b 1)
echo === [2/3] Nhận dạng bằng PhoWhisper và tính CER/WER ===
python eval\eval_intelligibility.py --asr vinai/PhoWhisper-small || (pause & exit /b 1)
echo === [3/3] Đo tốc độ (RTF) theo độ dài văn bản ===
python eval\eval_speed.py
echo.
echo Kết quả trong eval\results\ : intelligibility_table.md, speed_table.md, speed_chart.png
pause
