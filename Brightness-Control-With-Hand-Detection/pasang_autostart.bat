@echo off
rem Membuat program jalan otomatis (tanpa jendela) setiap kali login Windows.
set "ST=%APPDATA%\Microsoft\Windows\Start Menu\Programs\Startup"
> "%ST%\KontrolTanganUAS.bat" echo @echo off
>> "%ST%\KontrolTanganUAS.bat" echo call "%~dp0jalankan_tanpa_jendela.bat"
echo Autostart terpasang di: %ST%
pause
