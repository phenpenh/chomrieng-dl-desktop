@echo off
setlocal
echo === Building Chomrieng DL Desktop (.exe) ===
python -m pip install --upgrade pip
pip install -r requirements.txt pyinstaller
python -m pytest -q
pyinstaller ChomriengDL.spec --noconfirm
echo.
echo Done! Output folder: dist\ChomriengDL\ChomriengDL.exe
pause
