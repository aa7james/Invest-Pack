@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - refresh the "Hold Co Discount Tracker" bar on the dashboard.
rem
rem  Reads the eight holdco discount-to-NAV figures from your Bloomberg models
rem  (2026 - HoldCos.xlsx + 3.1 Setting the Scene SA Equities.xlsx) and pushes
rem  them to the dashboard. No Bloomberg Terminal needed - just run it on any PC
rem  where the Aylett "Research - Documents" folder is synced.
rem
rem  TIP: for the freshest numbers, open + refresh your HoldCos book first (so
rem  its Bloomberg prices recalc and save), then double-click this file.
rem ==========================================================================

set "HERE=%~dp0"
set "SCRIPT=%HERE%holdco_discounts.py"

if not exist "%SCRIPT%" (
  echo.
  echo  holdco_discounts.py is not next to this file.
  echo  Keep refresh_holdco_bar.bat and holdco_discounts.py in the same folder.
  echo.
  pause
  exit /b 1
)

echo.
echo  Reading the holdco discount models and updating the dashboard ...
echo.

py -3 -I "%SCRIPT%"
set "RC=%errorlevel%"

echo.
if not "%RC%"=="0" (
  echo ------------------------------------------------------------
  echo  Something went wrong ^(code %RC%^). Send Claude the message above.
  echo ------------------------------------------------------------
) else (
  echo ------------------------------------------------------------
  echo  Done. Open the dashboard, Equities tab, Hold Cos section, and
  echo  hard-reload the browser ^(Ctrl+Shift+R^) to see the updated bar.
  echo ------------------------------------------------------------
)
pause
