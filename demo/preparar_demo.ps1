# preparar_demo.ps1 — deja el conejo listo para la demo desde el PC (Windows, PowerShell).
#
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Ip 10.172.209.50   (si no, la busca sola)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Ventana off        (camara ya pegada al ojo)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Exposicion 150     (centro quemado)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion parar      (cierra kaira_server)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion estado
#
# PLAN C: la version de Miguel tal cual (commit dc585ac, sin los cambios de la app ni el recorte del ojo):
#   ... -VersionMiguel     (los botones de movimiento de la app no van: seguir/lidar/stop en la terminal de la Pi)
#
# Cambiar de modo sin la app (sin contrasena, el conejo ya tiene que estar arrancado):
#   ... -Accion lidar      RESPALDO: sigue solo con la lidar lo mas cercano delante (sin camara)
#   ... -Accion seguir     sigue con camara + lidar          ... -Accion observar   solo gira y mira
#   ... -Accion stop       motores sueltos (el programa sigue)  ... -Distancia 1.5   a cuanto se queda
#
# Pide la contrasena de la Pi una sola vez. Manda kaira_server.py, camara_lidar.py y arrancar_kaira.sh
# de este repo a la Pi y ahi: para lo que haya, guarda copia, revisa el hardware, arranca
# kaira_server.py desde ~/miguel y comprueba que la app puede moverlo.
param(
    [string]$Ip = "auto",           # auto: la busca en la red por su MAC (empieza por la IP de siempre)
    [ValidateSet("arrancar", "parar", "estado", "lidar", "seguir", "observar", "stop", "buscar")][string]$Accion = "arrancar",
    [string]$IpHabitual = "10.172.209.241",
    [string]$MacPi = "88-a2-9e-f1-0e-8e",   # la Wi-Fi de la Raspberry del conejo (no cambia)
    [double]$Distancia = 0,
    [switch]$VersionMiguel,
    [string]$CommitMiguel = "dc585ac",
    [ValidateSet("auto", "off")][string]$Ventana = "auto",
    [string]$Exposicion = "auto",
    [string]$Usuario = "antares"
)

$repo = Split-Path -Parent $PSScriptRoot
$pi = Join-Path $repo "pi"
$opciones = "-o StrictHostKeyChecking=accept-new -o ConnectTimeout=10"

function Read-Json($respuesta) {
    $texto = if ($respuesta.Content -is [byte[]]) { [Text.Encoding]::UTF8.GetString($respuesta.Content) } else { $respuesta.Content }
    return $texto | ConvertFrom-Json
}

function Find-Pi {
    # 1) la IP de siempre: si responde y no es otro aparato
    if (Test-Connection $IpHabitual -Count 1 -Quiet) {
        $linea = arp -a | Select-String ("^\s*" + [regex]::Escape($IpHabitual) + "\s")
        if (-not $linea -or $linea -match $MacPi) { return $IpHabitual }
    }
    # 2) la tabla de red del PC
    $linea = arp -a | Select-String $MacPi
    if ($linea) { return ($linea[0].ToString().Trim() -split "\s+")[0] }
    # 3) barrido: ping a toda la red del PC para que la Pi aparezca en la tabla
    Write-Host "  Buscando la Pi en la red (hasta 1-2 min)..."
    foreach ($cfg in Get-NetIPConfiguration | Where-Object { $_.IPv4DefaultGateway -and $_.NetAdapter.Status -eq "Up" }) {
        foreach ($dir in $cfg.IPv4Address) {
            $pref = [Math]::Max(19, $dir.PrefixLength)              # como mucho 8190 direcciones
            $b = ([Net.IPAddress]$dir.IPAddress).GetAddressBytes(); [Array]::Reverse($b)
            $n = [BitConverter]::ToUInt32($b, 0)
            $mascara = [uint32]([Math]::Pow(2, 32) - [Math]::Pow(2, 32 - $pref))
            $red = $n -band $mascara; $total = [uint32][Math]::Pow(2, 32 - $pref)
            $pings = for ($k = 1; $k -lt $total - 1; $k++) {
                $x = [BitConverter]::GetBytes([uint32]($red + $k)); [Array]::Reverse($x)
                (New-Object Net.NetworkInformation.Ping).SendPingAsync(([Net.IPAddress]$x).ToString(), 600)
            }
            try { [Threading.Tasks.Task]::WaitAll([Threading.Tasks.Task[]]$pings) } catch {}
            $linea = arp -a | Select-String $MacPi
            if ($linea) { return ($linea[0].ToString().Trim() -split "\s+")[0] }
        }
    }
    return $null
}

if ($Ip -eq "auto") {
    $encontrada = Find-Pi
    if (-not $encontrada) {
        Write-Host "No encuentro la Pi en esta red." -ForegroundColor Red
        Write-Host "  - Este PC y la Pi tienen que estar en la misma Wi-Fi (y la Pi encendida, ~1 min tras enchufarla)."
        Write-Host "  - Si sabes la IP (en la Pi: hostname -I):  ...preparar_demo.ps1 -Ip <IP>"
        exit 1
    }
    $Ip = $encontrada
    Write-Host "  Pi encontrada en $Ip" -ForegroundColor Green
}
if ($Accion -eq "buscar") { Write-Output $Ip; exit 0 }
$destino = "$Usuario@$Ip"

Write-Host "== Conejochichi -> $destino ($Accion)" -ForegroundColor Cyan

if (-not (Test-Connection $Ip -Count 2 -Quiet)) {
    Write-Host "No llego a la Pi en $Ip." -ForegroundColor Red
    Write-Host "  - Este PC y la Pi tienen que estar en la misma Wi-Fi."
    Write-Host "  - Si cambio de IP: en la Pi 'hostname -I' y luego:  ...preparar_demo.ps1 -Ip <IP>"
    exit 1
}

if ($Accion -in "lidar", "seguir", "observar", "stop") {
    $cuerpo = if ($Distancia -gt 0) { "{`"orden`":`"$Accion`",`"dist`":$($Distancia.ToString([Globalization.CultureInfo]::InvariantCulture))}" } else { "{`"orden`":`"$Accion`"}" }
    try {
        $r = Read-Json (Invoke-WebRequest -UseBasicParsing "http://${Ip}:8080/orden" -Method Post -Body $cuerpo -ContentType "application/json" -TimeoutSec 6)
        Write-Host "  [OK] $($r.respuesta)" -ForegroundColor Green
        exit 0
    } catch {
        $msg = if ($_.ErrorDetails.Message) { $_.ErrorDetails.Message } else { $_.Exception.Message }
        Write-Host "  [FALLO] $msg" -ForegroundColor Red
        Write-Host "  Si no responde: arrancalo con  ...preparar_demo.ps1  (sin -Accion)"
        exit 1
    }
}

if ($Accion -ne "arrancar") {
    ssh $opciones.Split(" ") $destino "bash ~/miguel/arrancar_kaira.sh $Accion"
    exit $LASTEXITCODE
}

if ($VersionMiguel) {
    # kaira_server.py y camara_lidar.py tal como los dejo Miguel; arrancar_kaira.sh el de ahora (solo arranca)
    $tmp = Join-Path $env:TEMP "conejochichi_miguel"
    Remove-Item $tmp -Recurse -Force -ErrorAction SilentlyContinue
    New-Item -ItemType Directory $tmp | Out-Null
    foreach ($f in "kaira_server.py", "camara_lidar.py") {
        cmd /c "git -C `"$repo`" show ${CommitMiguel}:pi/$f > `"$tmp\$f`""
        if ($LASTEXITCODE -ne 0) { Write-Host "No encuentro $f en el commit $CommitMiguel (git)" -ForegroundColor Red; exit 1 }
    }
    Copy-Item (Join-Path $pi "arrancar_kaira.sh") $tmp
    $pi = $tmp
    Write-Host "  PLAN C: version de Miguel ($CommitMiguel)" -ForegroundColor Yellow
}

foreach ($f in "kaira_server.py", "camara_lidar.py", "arrancar_kaira.sh") {
    if (-not (Test-Path (Join-Path $pi $f))) { Write-Host "Falta $pi\$f" -ForegroundColor Red; exit 1 }
}

$modo = if ($VersionMiguel) { "instalar" } else { "arrancar" }

# tar -> ssh dentro de cmd (PowerShell 5.1 estropea los datos binarios en las tuberias)
$remoto = "rm -rf ~/demo_nuevo && mkdir -p ~/demo_nuevo && tar -xf - -C ~/demo_nuevo 2>/dev/null; " +
          "tr -d '\r' < ~/demo_nuevo/arrancar_kaira.sh | KAIRA_VENTANA=$Ventana KAIRA_EXPOSICION=$Exposicion bash -s $modo"
cmd /c "tar -cf - -C `"$pi`" kaira_server.py camara_lidar.py arrancar_kaira.sh | ssh $opciones $destino `"$remoto`""
$codigo = $LASTEXITCODE

if ($VersionMiguel) {
    if ($codigo -ne 0) { exit $codigo }
    Write-Host ""
    Write-Host "== PLAN C: kaira_server.py de Miguel en primer plano (pide la contrasena otra vez)" -ForegroundColor Yellow
    Write-Host "   Escribe las ordenes y Enter:  observar | seguir | seguir 1.5 | lidar | lidar 1.5 | stop" -ForegroundColor Yellow
    Write-Host "   La app sigue sirviendo para pastillas y video (no para moverlo). Para salir: salir  o  Ctrl+C" -ForegroundColor Yellow
    Write-Host "   NO cierres esta ventana durante la demo: al cerrarla el conejo se para." -ForegroundColor Yellow
    ssh -t $opciones.Split(" ") $destino "cd ~/miguel && python3 kaira_server.py"
    exit $LASTEXITCODE
}

Write-Host "== Comprobando desde este PC" -ForegroundColor Cyan
try {
    $e = Read-Json (Invoke-WebRequest -UseBasicParsing "http://${Ip}:8080/estado" -TimeoutSec 6)
    if ($e.seguimiento) {
        Write-Host "  [OK] La Pi responde y la app puede moverlo (orden: $($e.seguimiento.orden))" -ForegroundColor Green
        Write-Host "  En la app: Ajustes -> IP $Ip"
    } else {
        Write-Host "  [AVISO] La Pi responde pero sin 'seguimiento': esta corriendo una version vieja" -ForegroundColor Yellow
    }
} catch {
    Write-Host "  [FALLO] La Pi no responde en el puerto 8080: $($_.Exception.Message)" -ForegroundColor Red
    if ($codigo -eq 0) { $codigo = 1 }
}
exit $codigo
