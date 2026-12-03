@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在启动 prompt-studio …
start "" /min pythonw app.py
timeout /t 3 >nul
start "" http://127.0.0.1:8000
exit
