@echo off
rem One-click refresh of the two hand-maintained SA Health Monitor charts
rem (Debt Profile table + Government Bond Ownership). Update 1. Economy.xlsm as
rem usual first - you do NOT need to close Excel.
cd /d "%~dp0"
echo Updating the SA Health Monitor charts from your Economy workbook...
echo.
py -3 "supabase\health_manual_update.py"
echo.
echo ===============================================================
echo  Finished. Refresh the dashboard to see the updated charts.
echo  You can close this window.
echo ===============================================================
pause
