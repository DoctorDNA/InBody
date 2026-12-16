@echo off
setlocal
title InBody Report
rem Double-click to pick a scan, or drag InBody PDFs (and optionally the last report) onto this file.
echo InBody Report (December 2026 version)
echo.
cd /d "%~dp0"
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
rem Nothing is written into this folder except reports, so it can live on any drive.
set PYTHONDONTWRITEBYTECODE=1
set "VENV=%LOCALAPPDATA%\InBody\venv"
set "VPY=%VENV%\Scripts\python.exe"

rem ---- find Python ------------------------------------------------------------
rem The scan reader needs 64-bit Python 3.11 to 3.14, so the newest Python may not work.
rem Use a suitable one if any is installed; otherwise install Python 3.13 for this user (one time).
set "PY="
set "TRIED313="
for %%V in (3.13 3.12 3.14 3.11) do call :try py -%%V
call :try python
for %%V in (313 312 314 311) do call :try "%LOCALAPPDATA%\Programs\Python\Python%%V\python.exe"
for %%V in (313 312 314 311) do call :try "%ProgramFiles%\Python%%V\python.exe"
if not defined PY goto :get313

:havepy
rem A setup made earlier with an unsuitable Python is removed and redone.
if exist "%VPY%" call :check "%VPY%" || rmdir /s /q "%VENV%"

rem ---- setup (first run, or after an update changes requirements.txt) ---------
fc /b "requirements.txt" "%VENV%\requirements.txt" >nul 2>nul
if not errorlevel 1 goto :ready
:setup
echo Setting up, this can take a few minutes the first time...
%PY% -c "import sys, platform; print('Using Python', sys.version.split()[0], platform.machine())"
if not exist "%VPY%" %PY% -m venv "%VENV%" || goto :retry313
"%VPY%" -m pip install --quiet --upgrade pip
"%VPY%" -m pip install --quiet --prefer-binary -r requirements.txt || goto :retry313
copy /y "requirements.txt" "%VENV%\requirements.txt" >nul
echo Setup complete.
echo.
:ready

rem ---- desktop shortcut: made once, and re-pointed if this folder moves -----------
set "SCMARK=%LOCALAPPDATA%\InBody\shortcut-for.txt"
set "SCFOR="
if exist "%SCMARK%" set /p SCFOR=<"%SCMARK%"
if /i not "%SCFOR%"=="%~dp0" (
    powershell -NoProfile -ExecutionPolicy Bypass -Command ^
      "$here=(Get-Location).Path; $lnk=Join-Path ([Environment]::GetFolderPath('Desktop')) 'InBody Report.lnk';" ^
      "$s=(New-Object -ComObject WScript.Shell).CreateShortcut($lnk); $s.TargetPath=Join-Path $here 'InBody Report.bat';" ^
      "$s.WorkingDirectory=$here; $s.IconLocation=(Join-Path $here 'inbody.ico')+',0'; $s.Description='Make an InBody report'; $s.Save();" ^
      "Set-Content -Path $env:SCMARK -Value ($here.TrimEnd('\')+'\') -Encoding ASCII" ^
      >nul 2>nul && (
        echo An "InBody Report" shortcut was added to your desktop.
        echo.
    )
)

"%VPY%" -m inbody.launcher %*
if errorlevel 1 goto :fail
exit /b 0

:fail
echo.
echo Something went wrong. The details are above.
pause
exit /b 1

rem ---- setup failed with this Python: switch to Python 3.13 and try once more ----
:retry313
if defined TRIED313 goto :fail
set "TRIED313=1"
if exist "%VENV%" rmdir /s /q "%VENV%"
echo.
echo That Python version didn't work for the scan reader. Switching to Python 3.13...
set "PY="
call :try py -3.13
call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
call :try "%ProgramFiles%\Python313\python.exe"
if defined PY goto :setup

:get313
set "TRIED313=1"
echo This program needs Python 3.13. Installing it now, one time only...
echo If Windows asks for permission, click Yes.
winget install -e --id Python.Python.3.13 --scope user --silent --accept-package-agreements --accept-source-agreements
set "PY="
call :try "%LOCALAPPDATA%\Programs\Python\Python313\python.exe"
call :try py -3.13
if not defined PY goto :nopython
if exist "%VENV%" rmdir /s /q "%VENV%"
goto :setup

:nopython
echo.
echo Python 3.13 could not be installed automatically.
echo On the page that opens, download "Python 3.13" (Windows installer, 64-bit),
echo install it, then double-click this again. Newer versions such as 3.15 won't work yet.
start "" https://www.python.org/downloads/windows/
pause
exit /b 1

rem ---- helpers ------------------------------------------------------------------
rem :check succeeds only for 64-bit, regular (not free-threaded) Python 3.11 to 3.14.
:check
%* -c "import sys, struct, sysconfig; sys.exit(0 if (3, 11) <= sys.version_info[:2] <= (3, 14) and struct.calcsize('P') == 8 and not sysconfig.get_config_var('Py_GIL_DISABLED') else 1)" >nul 2>nul
exit /b %errorlevel%

:try
if defined PY exit /b 0
call :check %* && set "PY=%*"
exit /b 0
