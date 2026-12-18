@echo off
setlocal EnableExtensions
title HM Railing Coords Export - Installer
cd /d "%~dp0"

echo ============================================================
echo  HM Railing Coords Export for Autodesk Fusion - Installer
echo  Huginn and Muninn Metalworks
echo ============================================================
echo.

set "PYCMD="

rem --- Look for a working Python 3. The Microsoft Store "python.exe" stub
rem --- exists on PATH but does not actually run Python, so test execution.
py -3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"

if not defined PYCMD (
    python -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1
    if not errorlevel 1 set "PYCMD=python"
)

if not defined PYCMD (
    python3 -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1
    if not errorlevel 1 set "PYCMD=python3"
)

if defined PYCMD goto :install

echo Python 3 was not found on this computer.
echo The installer script needs Python 3 to copy the add-in into Fusion.
echo.
choice /C YN /M "Install Python 3 automatically now"
if errorlevel 2 goto :nopython

where winget >nul 2>&1
if errorlevel 1 goto :manual

echo.
echo Installing Python 3.12 with winget. This can take a few minutes...
winget install -e --id Python.Python.3.12 --scope user --accept-package-agreements --accept-source-agreements
if errorlevel 1 goto :manual

rem Refresh PATH for this window (user + machine) so the new Python is found.
for /f "tokens=2,*" %%A in ('reg query "HKCU\Environment" /v Path 2^>nul') do set "USERPATH=%%B"
for /f "tokens=2,*" %%A in ('reg query "HKLM\SYSTEM\CurrentControlSet\Control\Session Manager\Environment" /v Path 2^>nul') do set "SYSPATH=%%B"
set "PATH=%SYSPATH%;%USERPATH%;%PATH%"

py -3 -c "import sys" >nul 2>&1
if not errorlevel 1 set "PYCMD=py -3"
if not defined PYCMD (
    python -c "import sys; sys.exit(0 if sys.version_info[0] == 3 else 1)" >nul 2>&1
    if not errorlevel 1 set "PYCMD=python"
)
if not defined PYCMD (
    if exist "%LOCALAPPDATA%\Programs\Python\Python312\python.exe" set PYCMD="%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
)
if defined PYCMD goto :install

echo.
echo Python was installed, but this window cannot find it yet.
echo Please close this window and double-click install_python.bat again.
goto :end

:manual
echo.
echo Automatic installation is not available.
echo Opening the Python download page in your browser...
echo When installing, tick "Add python.exe to PATH" on the first screen.
start "" "https://www.python.org/downloads/"
echo After Python is installed, double-click install_python.bat again.
goto :end

:nopython
echo.
echo Python was not installed. You can install it yourself from
echo https://www.python.org/downloads/  (tick "Add python.exe to PATH").
goto :end

:install
echo Using Python: %PYCMD%
echo.
%PYCMD% "%~dp0tools\install.py"
echo.

:end
pause
endlocal
