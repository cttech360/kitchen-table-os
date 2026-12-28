@echo off
rem Double-click this on Windows. It checks what is needed, then starts Kitchen Table.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start.ps1" %*
if errorlevel 1 pause
