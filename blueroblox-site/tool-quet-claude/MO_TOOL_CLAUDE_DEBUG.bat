@echo off
chcp 65001 >nul
cd /d "%~dp0"
python quet_lich_su_claude.py
pause
