@echo off
set "PYTHON_EXE=%LOCALAPPDATA%\Programs\Python\Python313\python.exe"

if exist "%PYTHON_EXE%" (
    echo Starting SchemeSaarthi AI with Python 3.13...
    "%PYTHON_EXE%" -m uvicorn main:app --reload --port 8000
) else (
    echo Python 3.13 not found at default location, trying system python...
    python -m uvicorn main:app --reload --port 8000
)
pause
