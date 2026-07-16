@echo off
REM ============================================================
REM  PW Classic Bot - Lancador (com janela de console)
REM  Use este arquivo se quiser ver mensagens de erro.
REM  Para iniciar sem janela, use o atalho "PW Bot".
REM ============================================================
title PW Classic Bot
cd /d "%~dp0"

where python >nul 2>nul
if %errorlevel%==0 (
    python main.py
    goto fim
)

where py >nul 2>nul
if %errorlevel%==0 (
    py main.py
    goto fim
)

echo.
echo [ERRO] Python nao foi encontrado no PATH.
echo Instale o Python em https://www.python.org/downloads/
echo e marque a opcao "Add Python to PATH" durante a instalacao.
echo.

:fim
echo.
echo (Pressione qualquer tecla para fechar esta janela)
pause >nul
