@echo off
title AURELIA Academe - Visual E2E Test
cd /d "%~dp0"
echo ============================================================
echo   AURELIA Academe - Visual End-to-End Test Launcher
echo ============================================================
echo.
python --version >nul 2>&1
if errorlevel 1 goto no_python
python -c "import selenium" >nul 2>&1
if not errorlevel 1 goto run_test
echo [INFO] Installing Selenium (one-time setup)...
python -m pip install selenium
if errorlevel 1 goto pip_err
:run_test
echo [INFO] Launching Google Chrome for visual E2E test...
echo.
python tests\e2e_test.py --speed normal
goto done
:no_python
echo [ERROR] Python not found in PATH.
goto done
:pip_err
echo [ERROR] Failed to install selenium.
:done
echo.
pause
