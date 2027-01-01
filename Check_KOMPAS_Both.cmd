@echo off
echo Open ONLY the saved test copies of M3D and CDW in KOMPAS-3D.
echo Read-only CAD data check; no renaming, marking, table creation or saving.
choice /C YN /M "Run the check of all open M3D/CDW test copies"
if not "%errorlevel%"=="1" exit /b 2
call "%~dp0Run_Windows.cmd" windows_entry.py check-both
pause
