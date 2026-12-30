@echo off
cd /d "%~dp0"
title Gyro Freecam

for %%f in (gyro.py page.html) do if not exist "%%f" (
  echo File %%f belum ada di folder ini.
  goto end
)

rem cari Python
set "PY="
set "LOCALPY=%LocalAppData%\Programs\Python\Python313\python.exe"
py -3 --version >nul 2>nul && set "PY=py -3"
if not defined PY (python --version >nul 2>nul && set "PY=python")
if not defined PY if exist "%LOCALPY%" set PY="%LOCALPY%"
if defined PY goto packages

echo Python belum ada, lagi di-install...
winget install -e --id Python.Python.3.13 --accept-package-agreements --accept-source-agreements
if exist "%LOCALPY%" set PY="%LOCALPY%"
if not defined PY (
  echo Python gagal di-install. Pasang dari python.org, terus jalanin START.bat lagi.
  goto end
)

:packages
echo Nyiapin library, pertama kali bisa beberapa menit...
if exist requirements.txt %PY% -m pip install -r requirements.txt || goto failed
%PY% -m pip install aiohttp cryptography mss pillow numpy qrcode || goto failed
cls
%PY% gyro.py
goto end

:failed
echo Install library gagal. Cek internet, terus screenshot jendela ini.

:end
pause
