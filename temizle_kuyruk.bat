@echo off
cd /d "%~dp0"
echo ============================================
echo  Argox yazici kuyrugunu temizle
echo ============================================
echo.
powershell -NoProfile -Command "Get-PrintJob -PrinterName 'Argox OS-214 plus series PPLA' -ErrorAction SilentlyContinue | ForEach-Object { Write-Host 'Iptal:' $_.Id; Remove-PrintJob -PrinterName 'Argox OS-214 plus series PPLA' -ID $_.Id -ErrorAction SilentlyContinue }"
echo.
echo Kuyruk temizlendi. Yaziciyi kapat-acin, sonra Test Yazdir deneyin.
pause
