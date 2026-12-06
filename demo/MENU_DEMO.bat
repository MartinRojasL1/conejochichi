@echo off
rem MENU_DEMO.bat - doble clic y elegir un numero. Usa demo\preparar_demo.ps1 de esta misma carpeta.
title Conejochichi - demo
cd /d "%~dp0.."
set "IP=10.172.209.241"
if not "%~1"=="" set "IP=%~1"
set "PS=powershell -NoProfile -ExecutionPolicy Bypass -File demo\preparar_demo.ps1"

:menu
cls
echo  ===================== CONEJOCHICHI - DEMO =====================
echo   IP de la Pi: %IP%
echo.
echo   1  ARRANCAR el conejo (pide la contrasena de la Pi)
echo   2  Arrancar SIN recorte del ojo (si la imagen sale rara)
echo   3  Arrancar con la imagen mas OSCURA (si el centro sale blanco)
echo.
echo   4  STOP (motores sueltos)
echo   5  WATCH (gira y mira, no avanza)
echo   6  FOLLOW (seguir con camara + lidar)
echo   7  PLAN B: LIDAR FOLLOW (solo lidar, sin camara)
echo   M  PLAN C: VERSION DE MIGUEL tal cual (ordenes escritas en su terminal)
echo.
echo   8  Ver ESTADO (pide la contrasena)
echo   9  CERRAR el programa del conejo (pide la contrasena)
echo   0  Cambiar la IP de la Pi
echo   S  Salir
echo  =================================================================
set "OPC="
set /p "OPC=  Escribe el numero y pulsa Enter: "
if not defined OPC goto menu
if /i "%OPC%"=="S" exit /b
if /i "%OPC%"=="0" set "OPC=10"
if /i "%OPC%"=="M" goto version_miguel
echo.
if "%OPC%"=="1"  %PS% -Ip %IP%
if "%OPC%"=="2"  %PS% -Ip %IP% -Ventana off
if "%OPC%"=="3"  goto oscura
if "%OPC%"=="4"  %PS% -Ip %IP% -Accion stop
if "%OPC%"=="5"  %PS% -Ip %IP% -Accion observar
if "%OPC%"=="6"  goto distancia_seguir
if "%OPC%"=="7"  goto distancia_lidar
if "%OPC%"=="8"  %PS% -Ip %IP% -Accion estado
if "%OPC%"=="9"  %PS% -Ip %IP% -Accion parar
if "%OPC%"=="10" goto cambiar_ip
goto pausa

:oscura
set "EXPO=150"
set /p "EXPO=  Exposicion (Enter = 150; mas bajo = mas oscuro, p. ej. 100 o 50): "
%PS% -Ip %IP% -Exposicion %EXPO%
goto pausa

:distancia_seguir
set "DIST=1.0"
set /p "DIST=  A cuantos metros se queda (Enter = 1.0; 0.6 / 1.5 / 2.0): "
%PS% -Ip %IP% -Accion seguir -Distancia %DIST%
goto pausa

:distancia_lidar
echo   Ponte DELANTE del conejo (entre 0,4 y 2 m) y que no haya nada mas cerca.
set "DIST=1.0"
set /p "DIST=  A cuantos metros se queda (Enter = 1.0): "
%PS% -Ip %IP% -Accion lidar -Distancia %DIST%
echo   Si te pierde: ponte delante y vuelve a elegir 7.
goto pausa

:version_miguel
echo   Instala la version de Miguel (sin mis cambios) y abre su terminal en la Pi.
echo   Escribe alli: observar / seguir / lidar / stop. NO cierres esa ventana durante la demo.
%PS% -Ip %IP% -VersionMiguel
goto pausa

:cambiar_ip
echo   La IP sale en la Pi con:  hostname -I
set /p "IP=  Nueva IP de la Pi: "
goto menu

:pausa
echo.
pause
goto menu
