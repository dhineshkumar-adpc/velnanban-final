@echo off
cd /d "%~dp0"
fc /b requirements.txt .installed >nul 2>&1 || (python -m pip install -r requirements.txt && copy /y requirements.txt .installed >nul)
start "" pythonw app.py %*
