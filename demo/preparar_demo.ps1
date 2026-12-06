# preparar_demo.ps1 — deja el conejo listo para la demo desde el PC (Windows, PowerShell).
#
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Ip 10.172.209.50
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Ventana off        (camara ya pegada al ojo)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Exposicion 150     (centro quemado)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion parar      (cierra kaira_server)
#   powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion estado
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
    [string]$Ip = "10.172.209.241",
    [ValidateSet("arrancar", "parar", "estado", "lidar", "seguir", "observar", "stop")][string]$Accion = "arrancar",
    [double]$Distancia = 0,
    [ValidateSet("auto", "off")][string]$Ventana = "auto",
    [string]$Exposicion = "auto",
    [string]$Usuario = "antares"
)

$repo = Split-Path -Parent $PSScriptRoot
$pi = Join-Path $repo "pi"
$destino = "$Usuario@$Ip"
$opciones = "-o StrictHostKeyChecking=accept-new -o ConnectTimeout=10"

function Read-Json($respuesta) {
    $texto = if ($respuesta.Content -is [byte[]]) { [Text.Encoding]::UTF8.GetString($respuesta.Content) } else { $respuesta.Content }
    return $texto | ConvertFrom-Json
}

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

foreach ($f in "kaira_server.py", "camara_lidar.py", "arrancar_kaira.sh") {
    if (-not (Test-Path (Join-Path $pi $f))) { Write-Host "Falta $pi\$f" -ForegroundColor Red; exit 1 }
}

# tar -> ssh dentro de cmd (PowerShell 5.1 estropea los datos binarios en las tuberias)
$remoto = "rm -rf ~/demo_nuevo && mkdir -p ~/demo_nuevo && tar -xf - -C ~/demo_nuevo 2>/dev/null; " +
          "tr -d '\r' < ~/demo_nuevo/arrancar_kaira.sh | KAIRA_VENTANA=$Ventana KAIRA_EXPOSICION=$Exposicion bash -s arrancar"
cmd /c "tar -cf - -C `"$pi`" kaira_server.py camara_lidar.py arrancar_kaira.sh | ssh $opciones $destino `"$remoto`""
$codigo = $LASTEXITCODE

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
