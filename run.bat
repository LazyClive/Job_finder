@echo off
setlocal
cd /d "%~dp0src"
python -m jobfinder %*
