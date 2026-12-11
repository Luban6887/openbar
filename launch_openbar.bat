@echo off
cd /d "%~dp0"
start "" pythonw "%~dp0openbar.py" --auto-off-done 60
