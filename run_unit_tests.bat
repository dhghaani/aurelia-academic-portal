@echo off
title AURELIA Academe - Unit Tests
cd /d "%~dp0"
echo ============================================================
echo   AURELIA Academe - Automated Unit Test Launcher
echo ============================================================
echo.
python --version >nul 2>&1
if errorlevel 1 goto no_python
python -c "import selenium" >nul 2>&1
if not errorlevel 1 goto run_tests
echo [INFO] Installing Selenium (one-time setup)...
python -m pip install selenium
if errorlevel 1 goto pip_err
:run_tests
echo [INFO] Running all 13 unit tests against index.html...
echo.
python tests\unit_runner.py
goto done
:no_python
echo [ERROR] Python not found in PATH.
goto done
:pip_err
echo [ERROR] Failed to install selenium.
:done
echo.
pause
