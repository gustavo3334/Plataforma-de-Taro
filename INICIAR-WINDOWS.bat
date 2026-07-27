@echo off
setlocal
cd /d %~dp0
where docker >nul 2>nul
if not errorlevel 1 (
  echo Iniciando a plataforma completa com Docker...
  docker compose up --build
  pause
  exit /b
)

echo Docker nao encontrado. Iniciando modo local simplificado...
where py >nul 2>nul
if errorlevel 1 (
  echo Python nao foi encontrado. Instale Python 3.11 ou superior.
  pause
  exit /b 1
)
if not exist .venv py -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r backend\requirements.txt
if not exist backend\.env copy backend\.env.local.example backend\.env >nul
cd backend
start "Keli Kali Worker" /B python -m app.worker
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
