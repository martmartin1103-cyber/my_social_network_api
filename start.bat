@echo off
REM Lancement en un clic sous Windows : double-cliquer sur ce fichier.
chcp 65001 >nul
cd /d "%~dp0"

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
echo  API lancee en HTTPS : https://127.0.0.1:8443/docs
echo  (certificat auto-signe : accepter l'avertissement du navigateur)
echo  Comptes : alice@example.com / bob@example.com / carol@example.com
echo  Mot de passe : motdepasse123
echo  Ctrl+C pour arreter
echo ============================================================
echo.
start "" https://127.0.0.1:8443/docs
python -m scripts.serve --host 127.0.0.1 --port 8443
pause
