@echo off
title Gestionnaire de Projets
color 0A
cd /d "%~dp0"

if not exist "venv\Scripts\python.exe" (
    echo  Environnement virtuel absent - creation en cours...
    python -m venv venv
    venv\Scripts\python.exe -m pip install -r requirements.txt
)

echo.
echo  ========================================
echo   Gestionnaire de Projets - Demarrage
echo  ========================================
echo.
echo  Adresse : http://localhost:8742
echo  Donnees : %~dp0data
echo.
echo  Ferme cette fenetre pour arreter le serveur
echo.

venv\Scripts\python.exe server.py

if errorlevel 1 (
    echo.
    echo  Le serveur s'est arrete avec une erreur.
    pause
)
