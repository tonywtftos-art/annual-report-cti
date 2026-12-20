@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PY=python
if exist ".venv\Scripts\python.exe" set PY=.venv\Scripts\python.exe
echo 正在啟動網頁，瀏覽器會自動打開；用完把這個黑色視窗關掉就好。
%PY% -c "import streamlit" 2>nul || %PY% -m pip install streamlit
start "" cmd /c "timeout /t 6 >nul & start http://localhost:8501"
%PY% -m streamlit run app.py --server.port 8501
pause
