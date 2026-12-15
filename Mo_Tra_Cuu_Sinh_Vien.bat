@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo ============================================================
echo   RIKKEI x PTIT - CONG TRA CUU HOC TAP SINH VIEN (TU VAN VIEN)
echo ============================================================
uv run python -m pmo crm
pause
