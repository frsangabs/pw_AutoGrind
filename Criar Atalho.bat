@echo off
REM ============================================================
REM  Cria o atalho "PW Bot" na Area de Trabalho (com icone).
REM  Basta dar um duplo-clique neste arquivo UMA vez.
REM ============================================================
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0criar_atalho.ps1"
echo.
pause
