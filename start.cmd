@echo off
setlocal

cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
) else (
    if exist "D:\software\caar-python-packages\fastapi" set "PYTHONPATH=D:\software\caar-python-packages;%PYTHONPATH%"
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
)
