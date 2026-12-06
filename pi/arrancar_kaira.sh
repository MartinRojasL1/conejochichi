#!/bin/bash
# arrancar_kaira.sh — deja el conejo listo para la demo en un solo paso (en la Pi).
#
#   bash arrancar_kaira.sh            para lo que haya, pone los archivos nuevos (si vienen de
#                                     ~/demo_nuevo), revisa el hardware y arranca kaira_server.py
#   bash arrancar_kaira.sh parar      para kaira_server.py (y los otros scripts de prueba)
#   bash arrancar_kaira.sh estado     que corre, que hardware ve y las ultimas lineas del log
#   bash arrancar_kaira.sh instalar   como arrancar, pero sin arrancar (para lanzarlo a mano en primer plano)
#
# Opciones (variables de entorno):
#   KAIRA_VENTANA=auto|off      recortar a la ventana del ojo (auto) o imagen entera (off)
#   KAIRA_EXPOSICION=auto|150   exposicion de la camara (auto o un numero; menos = mas oscuro)
#   KAIRA_ARGS="--bus /dev/ttyACM0"   argumentos extra para kaira_server.py
# Normalmente lo lanza demo/preparar_demo.ps1 desde el PC.

CARPETA="$HOME/miguel"                 # donde estan motor_test.py y los MobileNetSSD_deploy.*
NUEVOS="$HOME/demo_nuevo"              # lo que manda el PC
ARCHIVOS="kaira_server.py camara_lidar.py arrancar_kaira.sh"
SCRIPTS="kaira_server.py motor_radar_cam.py camara_lidar_call.py camara_lidar.py 3_motor_camara.py seguir_persona.py ver_persona.py ver_camara.py"
ACCION="${1:-arrancar}"

ok()    { echo "  [OK]    $*"; }
aviso() { echo "  [AVISO] $*"; }
fallo() { echo "  [FALLO] $*"; }

parar_todo() {
    echo "== Parando lo que haya corriendo"
    local alguno=0
    for s in $SCRIPTS; do
        if pgrep -f "python3 .*$s|python3 $s" >/dev/null; then
            echo "  parando $s"; pkill -INT -f "python3 .*$s|python3 $s"; alguno=1
        fi
    done
    [ $alguno = 0 ] && { ok "no habia nada corriendo"; return; }
    for _ in 1 2 3 4; do               # Ctrl+C: paran las ruedas y salen solos
        sleep 1
        pgrep -f "python3 .*($(echo $SCRIPTS | tr ' ' '|'))" >/dev/null || break
    done
    # Lanzado en segundo plano (nohup) ignora Ctrl+C: SIGTERM, que tambien para las ruedas
    if pgrep -f "python3 .*($(echo $SCRIPTS | tr ' ' '|'))" >/dev/null; then
        pkill -TERM -f "python3 .*($(echo $SCRIPTS | tr ' ' '|'))"
        for _ in 1 2 3 4 5; do
            sleep 1
            pgrep -f "python3 .*($(echo $SCRIPTS | tr ' ' '|'))" >/dev/null || break
        done
    fi
    if pgrep -f "python3 .*($(echo $SCRIPTS | tr ' ' '|'))" >/dev/null; then
        fallo "no consigo pararlo:"; pgrep -af "python3" | grep -v pgrep; exit 1
    fi
    ok "parado"
}

hardware() {
    echo "== Hardware"
    if ls /dev/video[0-9] >/dev/null 2>&1; then ok "camara: $(ls /dev/video[0-9] | head -1)"
    else aviso "camara USB: no aparece. Enchufala y vuelve a lanzar esto, o usa el modo lidar (sin camara)"; fi
    if ls /dev/ttyUSB* >/dev/null 2>&1; then ok "lidar: $(ls /dev/ttyUSB* | head -1)"
    else aviso "lidar: no aparece /dev/ttyUSB*. Sin lidar gira hacia la persona pero no se acerca"; fi
    for f in motor_test.py MobileNetSSD_deploy.prototxt MobileNetSSD_deploy.caffemodel; do
        [ -f "$CARPETA/$f" ] || fallo "falta $CARPETA/$f"
    done
}

estado() {
    echo "== Que corre"
    pgrep -af "python3" | grep -v pgrep || echo "  nada"
    hardware
    echo "== Ultimas lineas de $CARPETA/kaira.log"
    tail -n 15 "$CARPETA/kaira.log" 2>/dev/null | grep -v "WARN"
}

case "$ACCION" in
    parar)  parar_todo; exit 0 ;;
    estado) estado; exit 0 ;;
    arrancar|instalar) ;;
    *) echo "Uso: bash arrancar_kaira.sh [arrancar|parar|estado|instalar]"; exit 1 ;;
esac

echo "=================== Conejochichi: preparando la demo ==================="
mkdir -p "$CARPETA" || exit 1
parar_todo

# La copia vieja de la carpeta de inicio (5/12) confunde: si se arranca, la app no puede moverlo
if [ -f "$HOME/kaira_server.py" ]; then
    mv "$HOME/kaira_server.py" "$HOME/kaira_server_VIEJO_5dic.py" && ok "copia vieja de ~/kaira_server.py renombrada"
fi

if [ -d "$NUEVOS" ]; then
    echo "== Poniendo los archivos nuevos en $CARPETA"
    COPIA="$CARPETA/bak-$(date +%m%d-%H%M%S)"
    mkdir -p "$COPIA"
    for f in $ARCHIVOS; do
        [ -f "$CARPETA/$f" ] && cp "$CARPETA/$f" "$COPIA/"
        if [ -f "$NUEVOS/$f" ]; then tr -d '\r' < "$NUEVOS/$f" > "$CARPETA/$f"; fi
    done
    ok "nuevos: $ARCHIVOS  (copia de lo anterior en $COPIA)"
    rm -rf "$NUEVOS"
fi

hardware

echo "== Comprobando el codigo"
cd "$CARPETA" || exit 1
if python3 -m py_compile kaira_server.py camara_lidar.py; then ok "compila"
else fallo "kaira_server.py o camara_lidar.py tienen un error: no arranco"; exit 1; fi

if [ "$ACCION" = instalar ]; then
    ok "instalado en $CARPETA (sin arrancar)"
    exit 0
fi

echo "== Arrancando kaira_server.py (empieza en STOP: motores desactivados)"
VENTANA="${KAIRA_VENTANA:-auto}"; EXPO="${KAIRA_EXPOSICION:-auto}"
echo "  ventana del ojo: $VENTANA   exposicion: $EXPO   ${KAIRA_ARGS:+argumentos: $KAIRA_ARGS}"
: > kaira.log
KAIRA_VENTANA="$VENTANA" KAIRA_EXPOSICION="$EXPO" PYTHONUNBUFFERED=1 \
    setsid nohup python3 kaira_server.py $KAIRA_ARGS > kaira.log 2>&1 < /dev/null &

LISTO=0
for _ in $(seq 1 45); do               # camara + MobileNet + buscar el ojo: ~10-20 s
    sleep 1
    if grep -q "Kaira lista" kaira.log; then LISTO=1; break; fi
    if ! pgrep -f "python3 kaira_server.py" >/dev/null; then break; fi
done

echo "== Lo que dice kaira_server.py"
grep -E "camara|Camara|ventana|rueda|Rueda|AVISO|ERROR|Error|Traceback|lista|lidar" kaira.log \
    | grep -v "^ \|WARN" | head -n 15 | sed 's/^/  /'

if [ $LISTO = 1 ] && curl -s --max-time 5 http://localhost:8080/estado | grep -q '"seguimiento"'; then
    IP=$(hostname -I | awk '{print $1}')
    echo "=================================================================="
    echo "  LISTO. En la app: Ajustes -> IP  $IP"
    echo "  Empieza en STOP. En la app: Watch / Follow / Lidar follow (sin camara) / Stop"
    ls /dev/video[0-9] >/dev/null 2>&1 || echo "  SIN CAMARA: usa 'Lidar follow' en la app"
    echo "  Log en vivo: tail -f $CARPETA/kaira.log"
    echo "=================================================================="
else
    fallo "kaira_server.py no arranco bien. Las ultimas lineas del log:"
    tail -n 25 kaira.log | grep -v WARN | sed 's/^/    /'
    exit 1
fi
