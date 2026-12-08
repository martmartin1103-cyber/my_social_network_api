@echo off
REM Lancement en un clic sous Windows : double-cliquer sur ce fichier.
chcp 65001 >nul
cd /d "%~dp0"

REM Le projet complet doit se trouver a cote de ce fichier (cas classique : double-clic
REM sur start.bat DANS le ZIP telecharge : Windows ne sort alors que ce fichier).
if not exist "requirements.txt" goto :incomplet
if not exist "app\main.py" goto :incomplet

where py >nul 2>nul && (set PY=py -3) || (set PY=python)
%PY% --version >nul 2>nul
if errorlevel 1 (
    echo [ERREUR] Python est introuvable. Installez Python 3.11+ depuis https://www.python.org/downloads/
    echo          en cochant "Add python.exe to PATH", puis relancez ce fichier.
    pause
    exit /b 1
)

if not exist .venv (
    echo Creation de l'environnement virtuel...
    %PY% -m venv .venv || (echo [ERREUR] Creation du venv impossible & pause & exit /b 1)
)
call .venv\Scripts\activate.bat

echo Installation des dependances...
python -m pip install --quiet --disable-pip-version-check -r requirements.txt || (echo [ERREUR] pip install & pause & exit /b 1)

echo Chargement des donnees de demo (base remise a zero)...
python -m scripts.seed --reset >nul || (echo [ERREUR] seed & pause & exit /b 1)

echo.
echo ============================================================
echo  API lancee : http://127.0.0.1:8000/docs
echo  Comptes : alice@example.com / bob@example.com / carol@example.com
echo  Mot de passe : motdepasse123
echo  Ctrl+C pour arreter
echo ============================================================
echo.
start "" http://127.0.0.1:8000/docs
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b 0

:incomplet
echo [ERREUR] Fichiers du projet introuvables dans : %CD%
echo.
echo   start.bat doit etre lance depuis le dossier COMPLET du projet.
echo   - ZIP telecharge sur GitHub : clic droit sur le ZIP, "Extraire tout...",
echo     puis double-cliquer sur start.bat DANS le dossier extrait.
echo   - Ou cloner le depot : git clone https://github.com/martmartin1103-cyber/my_social_network_api.git
echo.
pause
exit /b 1
