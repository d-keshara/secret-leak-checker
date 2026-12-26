@echo off
rem Double-click this file, or drop a project folder on it.
title Secret Leak Checker
where python >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install it from https://www.python.org/downloads/
  echo and tick "Add python.exe to PATH" during setup.
) else (
  python "%~dp0leak_check.py" %*
)
echo.
pause
