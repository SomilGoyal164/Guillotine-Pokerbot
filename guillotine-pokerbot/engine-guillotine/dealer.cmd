@echo off
rem Runs the kit's CLI with the kit's own Python (.venv, made by dealer setup),
rem else whatever python is on the PATH, else the Python 3.12 launcher.
if exist "%~dp0.venv\Scripts\python.exe" goto venv
where python >nul 2>nul
if errorlevel 1 goto launcher
python "%~dp0engine\cli.py" %*
exit /b %errorlevel%
:venv
"%~dp0.venv\Scripts\python.exe" "%~dp0engine\cli.py" %*
exit /b %errorlevel%
:launcher
py -3.12 "%~dp0engine\cli.py" %*
exit /b %errorlevel%
