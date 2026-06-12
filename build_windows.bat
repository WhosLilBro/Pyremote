@echo off
REM build_windows.bat - PyRemote build script for Windows
REM Run from the pyremote folder (where run_server.py is located)

setlocal

echo ==============================
echo  PyRemote - Windows build
echo ==============================

REM Find Python: try py, then python, then python3
set PYTHON=
where py >nul 2>&1
if not errorlevel 1 set PYTHON=py

if "%PYTHON%"=="" (
    where python >nul 2>&1
    if not errorlevel 1 set PYTHON=python
)

if "%PYTHON%"=="" (
    where python3 >nul 2>&1
    if not errorlevel 1 set PYTHON=python3
)

if "%PYTHON%"=="" (
    echo [ERROR] Python not found. Install Python 3.8+ and add to PATH.
    pause
    exit /b 1
)

echo [INFO] Using: %PYTHON%
%PYTHON% --version

REM Install dependencies one by one to avoid shell interpretation issues
echo.
echo [1/3] Installing dependencies...
%PYTHON% -m pip install pyinstaller
%PYTHON% -m pip install mss
%PYTHON% -m pip install Pillow
%PYTHON% -m pip install pyautogui
%PYTHON% -m pip install cryptography
if errorlevel 1 (
    echo [ERROR] Failed to install dependencies.
    pause
    exit /b 1
)

REM Build server
echo.
echo [2/3] Building PyRemote_Server...
%PYTHON% -m PyInstaller build_server.spec --noconfirm
if errorlevel 1 (
    echo [ERROR] Server build failed.
    pause
    exit /b 1
)

REM Build client
echo.
echo [3/3] Building PyRemote_Client...
%PYTHON% -m PyInstaller build_client.spec --noconfirm
if errorlevel 1 (
    echo [ERROR] Client build failed.
    pause
    exit /b 1
)

echo.
echo ==============================
echo  Done!
echo  dist\PyRemote_Server\PyRemote_Server.exe
echo  dist\PyRemote_Client\PyRemote_Client.exe
echo.
echo  To deploy: copy the entire dist\PyRemote_Server\
echo  or dist\PyRemote_Client\ folder to the target PC.
echo ==============================
pause
