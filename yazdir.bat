@echo off
cd /d "%~dp0"
echo Argox OS-214 Plus - ornek yazdirma (raster -^> PPLA, indirme gerekmez)
echo.
python -c "from printer_send import print_label; print('Gonderildi:', print_label('Firuze', 2200, copies=1))"
pause
