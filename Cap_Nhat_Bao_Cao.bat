@echo off
chcp 65001 > nul
title CẬP NHẬT TỰ ĐỘNG 03 CỔNG BÁO CÁO QLCL — RIKKEI EDUCATION
color 0B

echo ===============================================================================
echo    HỆ THỐNG CẬP NHẬT TỰ ĐỘNG 03 CỔNG BÁO CÁO QLCL (HYBRID HARNESS-LOOP)
echo ===============================================================================
echo.
echo  Đang chạy vòng lặp: Dự báo v2 + 03 Cổng HTML + Executive Brief + Harness Gate...
echo  (Mặc định chạy offline nhanh từ dữ liệu mới nhất; thêm tham số --live để kéo LMS)
echo.

cd /d "%~dp0"
if "%1"=="--live" (
  uv run python -m pmo.loops.daily_loop
) else (
  uv run python -m pmo.loops.daily_loop --offline
)

echo.
echo ===============================================================================
echo  HOÀN TẤT! MỞ BÁO CÁO TẠI: output\01_Bao_Cao_Su_Dung_Thuong_Xuyen\HTML_Dashboards\
echo    - 00_Cong_Bao_Cao_QLDT.html   (Toàn cảnh Rikkei Education)
echo    - 01_He_Dai_Han_PTIT.html     (Hệ Dài hạn PTIT · 4 Tab)
echo    - 02_He_Ngan_Han.html         (Hệ Ngắn hạn · 4 Tab)
echo  Bản tóm tắt 0-scan cho AI: data\processed\executive_brief.md
echo ===============================================================================
echo.
pause
chcp 65001 >nul
cd /d "c:\Users\DELL\Desktop\AI-Agent\AI_PhantichchisoDT"
uv run python -m pmo.loops.daily_loop %*
