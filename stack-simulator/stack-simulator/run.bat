@echo off
cd /d "%~dp0"
pip install -r requirements.txt -q
python stack_simulator.py
pause
