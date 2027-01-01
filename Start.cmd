@echo off
call "%~dp0Run_Windows.cmd" windows_entry.py app
if errorlevel 1 pause
