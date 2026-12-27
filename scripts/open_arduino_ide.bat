@echo off
REM Arduino IDE 2.3.x Windows GPU sureci cokme hatasini (exit_code=-1073741515) onleyerek acar
set ELECTRON_RUN_AS_NODE=
start "" "%LOCALAPPDATA%\Programs\Arduino IDE\Arduino IDE.exe" --in-process-gpu --disable-gpu %*
