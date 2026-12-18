@echo off
chcp 65001 >nul
title AI Novel Generator - 本地创作工作台
echo ====================================================
echo   正在启动 AI Novel Generator 本地 Web 创作工作台...
echo ====================================================
where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [错误] 未检测到 Python，请先安装 Python 3.10+ 并勾选 Add to PATH。
    pause
    exit /b 1
)
python -c "import requests" >nul 2>nul
if %errorlevel% neq 0 (
    echo 首次运行，正在安装依赖 requests ...
    pip install -r requirements.txt
)
python web_app.py
pause
