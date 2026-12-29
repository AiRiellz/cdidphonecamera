@echo off
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
set VPY=.venv\Scripts\python.exe
echo Getting things ready, the first time takes a few minutes...
if not exist %VPY% (
  %PY% -m venv .venv || goto failed
)
%VPY% -m pip install --disable-pip-version-check -q aiohttp cryptography mss pillow || goto failed
%VPY% gyro.py
goto end
:failed
echo.
echo Setup failed. Check your internet, delete the .venv folder and try again.
:end
pause
