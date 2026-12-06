@echo off
rem Doble clic: prepara TODO para la demo (codigo, Pi, app y conejo) y abre el menu.
cd /d "%~dp0.."
powershell -NoProfile -ExecutionPolicy Bypass -File demo\INICIAR_DEMO.ps1 %*
