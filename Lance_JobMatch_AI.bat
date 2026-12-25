@echo off
cd /d "%USERPROFILE%\Desktop\JobMatch_IA_v2"
call "%USERPROFILE%\Desktop\JobMatch_AI\.venv\Scripts\python.exe" -m streamlit run "07_Dashboard\app.py"
pause