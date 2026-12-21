@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -m calculadora_costes
) else (
  py -3 -m calculadora_costes
)
if errorlevel 1 pause
endlocal
