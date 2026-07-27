@echo off
setlocal
cd /d %~dp0\..
if not exist .venv py -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
if not exist .env copy .env.local.example .env >nul
start "Keli Kali Worker" /B python -m app.worker
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
