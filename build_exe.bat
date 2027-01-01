@echo off
echo Cleaning old build...
rmdir /s /q build 2>nul
rmdir /s /q dist 2>nul
del /q *.spec 2>nul

echo Installing/Checking required libraries...
pip install reportlab openpyxl

echo Building PWD Account Manager (Desktop Window)...
pyinstaller --clean --noconfirm --onedir --windowed --name "PWD_Account_Manager" ^
  --add-data "app.py;." ^
  --add-data "db_manager.py;." ^
  --add-data "receipt_helper.py;." ^
  --add-data "menu1_master.py;." ^
  --add-data "menu2_tender.py;." ^
  --add-data "menu3_workorder.py;." ^
  --add-data "menu4_oldwork.py;." ^
  --add-data "menu5_bills.py;." ^
  --add-data "menu6_refund.py;." ^
  --add-data "menu7_reports.py;." ^
  --add-data "menu8_edit.py;." ^
  --add-data "mobile_sync.py;." ^
  --add-data "updater.py;." ^
  --copy-metadata streamlit ^
  --collect-all streamlit ^
  --collect-all webview ^
  --collect-all num2words ^
  --collect-all reportlab ^
  --collect-all openpyxl ^
  run_app.py

echo Build Complete!
pause
