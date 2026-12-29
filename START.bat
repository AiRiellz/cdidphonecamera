@echo off
cd /d "%~dp0"
set VPY=.venv\Scripts\python.exe
echo Getting things ready, the first time takes a few minutes...
if exist %VPY% goto packages

call :find
if defined PY goto venv
echo Python 3.10 or newer was not found.
choice /m "Install Python 3.14 now"
if errorlevel 2 goto nopython
winget install --id Python.Python.3.14 -e --source winget --scope user
call :find
if not defined PY goto nopython

:venv
%PY% -m venv .venv || goto failed
:packages
%VPY% -m pip install --disable-pip-version-check -q -r requirements.txt || goto failed
%VPY% gyro.py
goto end

:nopython
echo.
echo Python is needed. Get it from https://www.python.org/downloads/ and run this again.
goto end
:failed
echo.
echo Setup failed. Check your internet, delete the .venv folder and try again.
:end
pause
exit /b

rem Sets PY to the first Python that really runs and is new enough.
rem The last path is where winget puts it, as this window's PATH is not updated.
:find
set PY=
call :try py
call :try python
call :try "%LocalAppData%\Programs\Python\Python314\python.exe"
exit /b

:try
if defined PY exit /b
%* -c "import sys; sys.exit(sys.version_info < (3, 10))" >nul 2>nul && set PY=%*
exit /b
