@echo off
echo.
echo ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
echo    MLD QuoteGen — Generateur de presentations
echo ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo ERREUR: Python n'est pas installe.
    echo Telechargez-le sur https://www.python.org
    pause
    exit /b
)

if not exist "venv" (
    echo Creation de l'environnement virtuel...
    python -m venv venv
)

call venv\Scripts\activate.bat

echo Installation des dependances...
pip install -q -r requirements.txt

echo.
echo Pret ! Ouverture sur http://localhost:5000
echo Ctrl+C pour arreter
echo.

python app.py
pause
