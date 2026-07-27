@echo off
setlocal
cd /d %~dp0
where docker >nul 2>nul
if not errorlevel 1 (
  docker compose up --build
  pause
  exit /b
)
call scripts\start-windows.bat
