@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo  Argox yazici sifirlama
echo  ======================
echo  1. Yazicinin ON/OFF dugmesine basin (DUR)
echo  2. Windows kuyrugu temizleniyor...
powershell -NoProfile -Command "Get-PrintJob -PrinterName 'Argox OS-214 plus series PPLA' -ErrorAction SilentlyContinue | ForEach-Object { Remove-PrintJob -PrinterName 'Argox OS-214 plus series PPLA' -ID $_.Id -ErrorAction SilentlyContinue }"
echo  3. Yaziciyi acin, FEED tusuna 2-3 sn basin (bosluk kalibrasyonu)
echo  4. Web arayuzunde mod: Surucu GDI secili olsun
echo.
pause
