@echo off

call build.bat
if errorlevel 1 exit /b 1

echo.
echo =========================================
echo Uploading to TestPyPI...
echo =========================================

echo ==============
set VENV=.testvenv
set PYTHON=%VENV%\Scripts\python.exe

%PYTHON% -m twine upload --repository testpypi dist/*
if errorlevel 1 exit /b 1

echo.
echo TestPyPI upload completed successfully.
pause