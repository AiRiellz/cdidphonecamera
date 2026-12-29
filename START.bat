@echo off
cd /d "%~dp0"
set PY=py
where py >nul 2>nul || set PY=python
echo Getting things ready, the first time takes a few minutes...
%PY% -m pip install aiohttp cryptography mss pillow || goto end
%PY% gyro_freecam_v3.py
:end
pause
