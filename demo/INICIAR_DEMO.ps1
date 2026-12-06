# INICIAR_DEMO.ps1 — todo lo de la demo en un paso (lo lanza INICIAR_DEMO.bat con doble clic):
#   1. actualiza el codigo desde GitHub (si hay internet)
#   2. busca la Pi en la red
#   3. abre la app (Expo) en otra ventana, ya con la IP de la Pi
#   4. arranca el conejo (pide la contrasena de la Pi una vez)
#   5. deja abierto el menu para la demo
param([switch]$SinApp, [switch]$SinPull, [string]$Ip = "auto")

$repo = Split-Path -Parent $PSScriptRoot
$app = Join-Path $repo "app"
$script = Join-Path $PSScriptRoot "preparar_demo.ps1"
Set-Location $repo
$Host.UI.RawUI.WindowTitle = "Conejochichi - iniciar demo"

function Write-Paso($n, $texto) { Write-Host ""; Write-Host "[$n/5] $texto" -ForegroundColor Cyan }

Write-Paso 1 "Actualizando el codigo desde GitHub"
if ($SinPull) { Write-Host "  (saltado)" }
else {
    git -C $repo pull --ff-only 2>&1 | ForEach-Object { "  $_" }
    if ($LASTEXITCODE -ne 0) { Write-Host "  [AVISO] No se pudo actualizar (sin internet o cambios locales): sigo con lo que hay" -ForegroundColor Yellow }
}

Write-Paso 2 "Buscando la Pi del conejo"
if ($Ip -eq "auto") {
    $Ip = powershell -NoProfile -ExecutionPolicy Bypass -File $script -Accion buscar | Select-Object -Last 1
    if (-not $Ip -or $Ip -notmatch '^\d+\.\d+\.\d+\.\d+$') {
        Write-Host "  Escribe la IP de la Pi (en la Pi: hostname -I) o pulsa Enter para usar 10.172.209.241:" -ForegroundColor Yellow
        $Ip = Read-Host "  IP"
        if (-not $Ip) { $Ip = "10.172.209.241" }
    }
}
Write-Host "  Pi: $Ip" -ForegroundColor Green

Write-Paso 3 "Abriendo la app (Expo) en otra ventana"
if ($SinApp) { Write-Host "  (saltado)" }
else {
    # Cierro cualquier Expo abierto (el viejo de la carpeta del zip, o uno con otra IP) para abrirlo con la buena
    foreach ($c in Get-NetTCPConnection -LocalPort 8081 -State Listen -ErrorAction SilentlyContinue) {
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
        if ($p -and $p.Name -eq "node.exe") {
            Write-Host "  Cierro el Expo que ya estaba abierto (lo reabro con la IP $Ip)"
            Stop-Process -Id $p.ProcessId -Force -ErrorAction SilentlyContinue
            Start-Sleep 1
        }
    }
    if (Get-NetTCPConnection -LocalPort 8081 -State Listen -ErrorAction SilentlyContinue) {
        Write-Host "  [AVISO] Algo que no es Expo ocupa el puerto 8081: Expo te preguntara si usa otro (di Y)" -ForegroundColor Yellow
    }
    & {
        # El "if" va entre parentesis: si no, cmd se salta todo lo de detras cuando no hace falta instalar
        $cmd = "title App Conejochichi (NO CERRAR) & cd /d `"$app`" & set `"EXPO_PUBLIC_KAIRA_IP=$Ip`" & " +
               "(if not exist node_modules (echo Instalando la app la primera vez... & npm install)) & npx expo start -c"
        Start-Process cmd -ArgumentList "/k", $cmd
        Write-Host "  Abierta en otra ventana 'App Conejochichi'. Escanea su QR con el movil (ya va a $Ip)."
        Write-Host "  Si el movil no conecta: en esa ventana Ctrl+C y  npx expo start -c --tunnel"
    }
}

Write-Paso 4 "Arrancando el conejo"
& powershell -NoProfile -ExecutionPolicy Bypass -File $script -Ip $Ip
$ok = $LASTEXITCODE -eq 0
if (-not $ok) {
    Write-Host ""
    Write-Host "  El conejo no arranco bien (mira arriba). En el menu: 1 para reintentar, 7 plan B (lidar), M plan C." -ForegroundColor Yellow
}

Write-Paso 5 "Menu de la demo"
Write-Host "  Abriendo el menu (Stop / Watch / Follow / Lidar / ...)."
& cmd /c "`"$PSScriptRoot\MENU_DEMO.bat`" $Ip"
