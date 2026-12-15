# Đăng ký 2 tác vụ tự động Windows Task Scheduler cho Hệ thống PMO (0 Token AI)
# Chạy 1 lần duy nhất bằng PowerShell: powershell -ExecutionPolicy Bypass -File scripts\setup_windows_automation.ps1

$ProjectRoot = "c:\Users\DELL\Desktop\AI-Agent\AI_PhantichchisoDT"
$UvExe = (Get-Command uv -ErrorAction SilentlyContinue).Source
if (-not $UvExe) { $UvExe = "uv" }

# 1. Daily Loop: 08:00 sáng Thứ 2 - Thứ 6
$DailyAction = New-ScheduledTaskAction -Execute $UvExe -Argument "run python -m pmo.loops.daily_loop" -WorkingDirectory $ProjectRoot
$DailyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At 8:00AM
Register-ScheduledTask -TaskName "PMO_Rikkei_Daily_0800" -Action $DailyAction -Trigger $DailyTrigger -Description "Tu dong quet hoc vu sang va cap nhat Cong Bao cao Rikkei Education (0 token)" -Force | Out-Null

# 2. Weekly Loop: 07:30 sáng Thứ 2 hàng tuần (Full Refresh + Gate G0-G4 + Deploy GitHub Pages)
$WeeklyAction = New-ScheduledTaskAction -Execute $UvExe -Argument "run python -m pmo.loops.weekly_loop --deploy" -WorkingDirectory $ProjectRoot
$WeeklyTrigger = New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday -At 7:30AM
Register-ScheduledTask -TaskName "PMO_Rikkei_Weekly_Mon_0730" -Action $WeeklyAction -Trigger $WeeklyTrigger -Description "Tu dong cap nhat toan bo chi so tuan, kiem dinh Gate G0-G4 va deploy GitHub Pages" -Force | Out-Null

Write-Host "Da dang ky thanh cong 2 tac vu tu dong Windows Task Scheduler:" -ForegroundColor Green
Write-Host "  1. PMO_Rikkei_Daily_0800      (Thu 2 - Thu 6 luc 08:00)"
Write-Host "  2. PMO_Rikkei_Weekly_Mon_0730 (Thu 2 hang tuan luc 07:30)"
