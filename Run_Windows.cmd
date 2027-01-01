@echo off
setlocal
cd /d "%~dp0"
where py.exe >nul 2>nul
if errorlevel 1 goto python
py -3 -c "import sys; sys.exit(0 if sys.platform == 'win32' and sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto python
py -3 %*
exit /b %errorlevel%
:python
where python.exe >nul 2>nul
if errorlevel 1 goto missing
python -c "import sys; sys.exit(0 if sys.platform == 'win32' and sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto missing
python %*
exit /b %errorlevel%
:missing
echo Native Windows Python 3.10+ not found. Install Python and tkinter.
exit /b 2
