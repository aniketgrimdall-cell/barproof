@echo off
cd /d "%~dp0"
echo Open http://127.0.0.1:7416 in your browser when ready.
uv run --locked python app.py
if errorlevel 1 pause
