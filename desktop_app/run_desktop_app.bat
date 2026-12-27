@echo off
cd /d "%~dp0.."
if not exist ".venv\Scripts\python.exe" (
  echo HATA: .venv bulunamadi! Once sanal ortami kurun.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m desktop_app.main
