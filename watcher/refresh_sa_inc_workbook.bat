@echo off
setlocal enabledelayedexpansion
rem ==========================================================================
rem  Invest-Pack - refresh the two SA Inc charts in the SA Equities section:
rem    * SA Inc Equally-Weighted Indexed Return vs All Share  (indexed combo)
rem    * SA Inc Drivers                                       (ranked table)
rem
rem  Reads the computed output straight from your Bloomberg workbook:
rem    3.2 Setting the Scene SA Equities.xlsx
rem  (BB DATA sheet = indexed daily series, SA INC STOCKS sheet = driver ranking)
rem  and pushes it to the dashboard. No Bloomberg Terminal needed - just run it on
rem  any PC where the Aylett "Research - Documents" folder is synced.
rem
rem  TIP: for the freshest numbers, open + refresh that workbook first (so its
rem  Bloomberg data recalcs and saves), then double-click this file.
rem ==========================================================================

set "HERE=%~dp0"
set "SCRIPT=%HERE%sa_inc_from_workbook.py"

if not exist "%SCRIPT%" (
  echo.
  echo  sa_inc_from_workbook.py is not next to this file.
  echo  Keep refresh_sa_inc_workbook.bat and sa_inc_from_workbook.py in the same folder.
  echo.
  pause
  exit /b 1
)

echo.
echo  Reading the 3.2 SA Equities workbook and updating the dashboard ...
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
  echo  Done. Open the dashboard, Equities tab, SA Equities section, and
  echo  hard-reload the browser ^(Ctrl+Shift+R^) to see the updated charts.
  echo ------------------------------------------------------------
)
pause
