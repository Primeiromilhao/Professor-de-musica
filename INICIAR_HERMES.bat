@echo off
chcp 65001 >nul
cd /d "%~dp0"
title HERMES - motor de dedilhado
rem Liga o HERMES com o motor de dedilhado em http://localhost:8000
set "PY=python"
where py >nul 2>nul && set "PY=py -3"
if not exist ".venv\Scripts\python.exe" (
  echo A preparar o HERMES pela primeira vez ^(alguns minutos^)...
  %PY% -m venv .venv || goto erro
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto erro
)
echo.
echo HERMES a funcionar em http://localhost:8000  ^(deixe esta janela aberta; feche-a para desligar^)
start "" cmd /c "timeout /t 3 >nul & start http://localhost:8000/"
".venv\Scripts\python.exe" -m violin_annotator.server --porta 8000
goto fim
:erro
echo.
echo Nao foi possivel preparar o HERMES. Instale o Python 3 (https://www.python.org/downloads/ -
echo marque "Add python.exe to PATH") e volte a fazer duplo clique neste ficheiro.
pause
:fim
