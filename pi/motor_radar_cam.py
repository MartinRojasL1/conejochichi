"""motor_radar_cam.py — el conejo mantiene a la persona centrada y, con la orden "seguir", se acerca a ella.

Junta camara_lidar.py (persona + distancia con la lidar) con las ruedas STS3215 (STSBus de motor_test.py).

Uso en la Pi (en la misma carpeta: camara_lidar.py, motor_test.py y los dos MobileNetSSD_deploy.*):
  python3 motor_radar_cam.py --sin-motores      calcula y muestra las ordenes, sin mover las ruedas
  python3 motor_radar_cam.py                    lidar en /dev/ttyUSB0, ruedas por /dev/ttyAMA0
  python3 motor_radar_cam.py /dev/ttyUSB1       lidar en otro puerto
  python3 motor_radar_cam.py --bus /dev/ttyACM0 ruedas por la placa Waveshare (USB)
  - Navegador: http://<IP-de-la-Pi>:8000  -> camara + lidar + orden a las ruedas (arriba)
  - http://<IP-de-la-Pi>:8000/estado       -> {"orden", "modo", "error_deg", "distancia_m", "avance", "giro", ...}
  - Ctrl+C para salir. Las ruedas se paran solas, tambien si se cae el SSH.

Comandos en la terminal mientras corre (escribir y pulsar Enter):
  seguir        sigue a la ultima persona localizada y se acerca hasta DIST_OBJETIVO_M
  seguir 1.5    lo mismo, quedandose a 1.5 m
  dist 0.8      cambia la distancia sin cambiar de modo
  centrar       solo gira para mantenerla centrada (modo al arrancar)
  parar         ruedas quietas; el script sigue corriendo
  salir         para las ruedas y cierra el programa (como Ctrl+C). Para pausar sin cerrar: parar
  ayuda         lista de comandos

Como decide (angulos del contrato: 0 = delante, + = izquierda):
  Giro: si |error| > ZONA_ARRANQUE_DEG gira hacia la persona (GANANCIA * error, max. GIRO_MAX)
        hasta que |error| < ZONA_MUERTA_DEG.
  Avance (solo en "seguir"): si esta mas de DIST_TOLERANCIA_M por encima de la distancia elegida, avanza
        con GANANCIA_DIST * (distancia - objetivo) (entre VEL_MIN y VEL_MAX) hasta llegar. Nunca va marcha atras.
        Cuanto mas torcida esta la persona, mas lento (nada a mas de ANGULO_AVANCE_DEG: primero gira).
        Sin distancia de la lidar no avanza. Si la lidar ve algo en el pasillo de delante (FRENO_M), no avanza.
  Sigue a la persona mas parecida (angulo y distancia) a la de la deteccion anterior.
  Sin persona (o sin detecciones) durante PERDIDA_S -> para; cuando reaparece alguien, sigue con el.

Las calibraciones de la camara (FOV_H_DEG, DESFASE_DEG, CAM_X_M, CAM_Y_M) se cambian en camara_lidar.py.

Primera prueba de "seguir": conejo levantado, persona centrada a ~2 m. Las dos ruedas deben girar hacia
  DELANTE y pararse al acercarte a 1 m. Si giran hacia atras: INVERTIR_AVANCE = True.
"""
import json
import os
import signal
import sys
import threading
import time
import traceback
from http.server import ThreadingHTTPServer

import numpy as np

# ---- Ajustes ------------------------------------------------------------------------------
WHEEL_LEFT, WHEEL_RIGHT = 2, 1   # como en seguir_persona.py: la izquierda es el ID 2
# Giro (probado el 5/12)
GANANCIA = 25              # unidades de servo por grado de error (20 deg de error -> 500)
GIRO_MAX = 1000            # velocidad maxima de cada rueda al girar (unidades del servo, max. 3000)
ZONA_MUERTA_DEG = 4.0      # dentro de +-4 deg: centrado, deja de girar
ZONA_ARRANQUE_DEG = 8.0    # ya centrado, solo vuelve a girar si se sale de +-8 deg (evita temblores)
INVERTIR_GIRO = True       # probado el 5/12: con False giraba hacia el lado contrario
# Avance (orden "seguir")
DIST_OBJETIVO_M = 1.0      # distancia a la que se queda; se cambia en marcha con: dist 1.5
DIST_MIN_OBJETIVO_M, DIST_MAX_OBJETIVO_M = 0.4, 4.0   # limites para lo que se escribe en la terminal
DIST_TOLERANCIA_M = 0.10   # solo arranca si esta mas de 10 cm mas lejos que el objetivo (evita tirones)
GANANCIA_DIST = 3000       # unidades de servo por metro de mas (0.3 m de mas -> 900)
VEL_MAX = 2000             # velocidad maxima de avance (unidades del servo, max. 3000)
VEL_MIN = 300              # velocidad minima mientras avanza: si no, se acerca cada vez mas lento y no llega
ANGULO_AVANCE_DEG = 30.0   # con la persona a mas de 30 deg no avanza: primero gira
FRENO_M = 0.35             # algo en el pasillo de delante a menos de 35 cm -> no avanza (0 = desactivado)
ANCHO_PASILLO_M = 0.25     # ancho del pasillo que vigila (un poco mas que el conejo)
INVERTIR_AVANCE = False    # True si al "seguir" las ruedas van hacia atras
# Comun
SUAVIZADO = 0.5            # peso de la medida nueva: 1 = sin suavizar; menos = mas suave pero mas lento
PERDIDA_S = 1.0            # sin persona (o sin detecciones) durante este tiempo -> parar
USAR_ANGULO_LIDAR = False  # False: angulo del centro del recuadro (camara). True: angulo de la lidar
                           # (solo con camara_lidar.py ya calibrado; al andar, las piernas lo hacen saltar)
PERIODO_DETECCION = 0.1    # s entre detecciones (camara_lidar usa 0.3; mas rapido = control mas fino)
ANCHO_WEB = 640            # imagen al navegador mas pequena: deja CPU para la deteccion

# ---- Argumentos (antes de importar camara_lidar, que lee el puerto de la lidar de sys.argv[1]) ----
_args = sys.argv[1:]
SIN_MOTORES = "--sin-motores" in _args
if SIN_MOTORES:
    _args.remove("--sin-motores")
PUERTO_BUS = None
if "--bus" in _args:
    _k = _args.index("--bus")
    if _k + 1 >= len(_args):
        sys.exit("Falta el puerto despues de --bus (ejemplo: --bus /dev/ttyACM0)")
    PUERTO_BUS = _args[_k + 1]
    del _args[_k:_k + 2]
sys.argv = sys.argv[:1] + _args[:1]

import camara_lidar as cl          # noqa: E402  (al importarlo abre la camara y carga la red)
from motor_test import STSBus      # noqa: E402

cl.PERIODO_DETECCION = PERIODO_DETECCION
cl.ANCHO_WEB = ANCHO_WEB


# ---- Ruedas --------------------------------------------------------------------------------
class Ruedas:
    """Manda la velocidad a las dos ruedas. Con --sin-motores no abre el bus y solo la apunta."""

    def __init__(self, puerto, activas):
        self.candado = threading.Lock()
        self.apagadas = False
        self.ultima = None          # (izq, der) enviada
        self.t_envio = 0.0
        self.bus = None
        if not activas:
            return
        self.bus = STSBus(puerto) if puerto else STSBus()
        for sid in (WHEEL_LEFT, WHEEL_RIGHT):
            modo = self.bus.info(sid)[3]
            if modo is None:
                print(f"AVISO: la rueda ID {sid} no responde. Revisa con: python3 motor_test.py scan")
            elif modo != "wheel":
                print(f"AVISO: la rueda ID {sid} esta en modo {modo}. Cambiala: python3 motor_test.py wheel {sid}")
            self.bus.torque(sid, True)

    def mover(self, izq, der, forzar=False):
        """Velocidad de cada rueda (+ = hacia delante). Solo escribe en el bus si cambia (o cada 1 s)."""
        izq, der = int(izq), int(der)
        with self.candado:
            if self.apagadas:
                return
            if not forzar and (izq, der) == self.ultima and time.monotonic() - self.t_envio < 1.0:
                return
            if self.bus:
                self.bus.set_speed(WHEEL_LEFT, izq)
                self.bus.set_speed(WHEEL_RIGHT, -der)   # la derecha va montada al reves (motor_test drive)
            self.ultima, self.t_envio = (izq, der), time.monotonic()

    def parar(self):
        self.mover(0, 0, forzar=True)

    def apagar(self):
        """Para las ruedas y bloquea cualquier orden posterior (al salir).
        Primero bloquea y despues manda el 0: al reves, el control colaba otra velocidad justo despues
        del 0 y las ruedas seguian girando hasta quitar la bateria (el STS3215 guarda la ultima velocidad).
        Manda el 0 dos veces (por si se pierde un paquete) y quita el par de las ruedas."""
        with self.candado:
            self.apagadas = True
            self.ultima = (0, 0)
            if self.bus:
                try:
                    for _ in range(2):
                        for sid in (WHEEL_LEFT, WHEEL_RIGHT):
                            self.bus.set_speed(sid, 0)
                    for sid in (WHEEL_LEFT, WHEEL_RIGHT):
                        self.bus.torque(sid, False)      # sin par: la rueda queda suelta; al arrancar se activa
                except Exception as e:
                    print("AVISO: no pude parar las ruedas por el bus:", e)
                finally:
                    self.bus.ser.close()


# ---- Ordenes desde la terminal -------------------------------------------------------------
AYUDA = (f"Comandos (escribe y pulsa Enter):\n"
         f"  seguir        me acerco a la ultima persona localizada hasta {DIST_OBJETIVO_M:.1f} m\n"
         f"  seguir 1.5    lo mismo, a 1.5 m\n"
         f"  dist 0.8      cambia la distancia sin cambiar de modo\n"
         f"  centrar       solo giro para mantenerla centrada\n"
         f"  parar         ruedas quietas\n"
         f"  salir         para las ruedas y cierra el programa (como Ctrl+C)\n"
         f"  ayuda         esta lista")
SINONIMOS = {"sigue": "seguir", "exit": "salir", "quit": "salir", "follow": "seguir", "centra": "centrar", "para": "parar", "stop": "parar",
             "quieto": "parar", "distancia": "dist"}
candado_ordenes = threading.Lock()
ordenes = {"modo": "centrar", "dist": DIST_OBJETIVO_M}


def ejecutar(linea):
    """Aplica un comando de la terminal y devuelve la respuesta para imprimir."""
    partes = linea.strip().lower().replace(",", ".").split()
    if not partes:
        return ""
    cmd = SINONIMOS.get(partes[0], partes[0])
    if cmd == "salir":
        os.kill(os.getpid(), signal.SIGINT)            # como Ctrl+C: para las ruedas y cierra el programa
        return "SALIR: paro las ruedas y cierro el programa"
    if cmd not in ("seguir", "centrar", "parar", "dist"):
        return AYUDA
    dist = None
    if len(partes) > 1 and cmd in ("seguir", "dist"):
        try:
            dist = float(partes[1])
        except ValueError:
            return f"No entiendo '{partes[1]}': escribe la distancia en metros, por ejemplo: {cmd} 1.5"
        if not DIST_MIN_OBJETIVO_M <= dist <= DIST_MAX_OBJETIVO_M:
            return f"La distancia tiene que estar entre {DIST_MIN_OBJETIVO_M} y {DIST_MAX_OBJETIVO_M} m"
    with candado_ordenes:
        if dist is not None:
            ordenes["dist"] = dist
        if cmd != "dist":
            ordenes["modo"] = cmd
        d = ordenes["dist"]
    if cmd == "dist":
        return f"Distancia objetivo: {d:.2f} m" + ("" if dist is not None else "  (para cambiarla: dist 1.5)")
    if cmd == "seguir":
        with candado_estado:
            nadie = estado["error_deg"] is None
        return (f"SEGUIR: me acerco hasta {d:.2f} m"
                + ("  (ahora no veo a nadie: sigo a la primera persona que aparezca)" if nadie else ""))
    return {"centrar": "CENTRAR: solo giro, no avanzo", "parar": "PARAR: ruedas quietas"}[cmd]


def leer_terminal():
    print(AYUDA)
    for linea in sys.stdin:
        respuesta = ejecutar(linea)
        if respuesta:
            print(respuesta)


# ---- Control -------------------------------------------------------------------------------
candado_estado = threading.Lock()
estado = {"orden": "centrar", "dist_objetivo_m": DIST_OBJETIVO_M, "modo": "arrancando", "error_deg": None,
          "distancia_m": None, "giro": 0, "avance": 0, "izq": 0, "der": 0, "deteccion_hz": 0.0,
          "motores": not SIN_MOTORES, "texto": "arrancando"}


def angulo(p, ancho):
    """Angulo de la persona para el robot (grados, + = izquierda)."""
    if USAR_ANGULO_LIDAR:
        return p["angulo"]          # lidar si midio algo; si no, camara + desfase (ya lo hace camara_lidar)
    x1, _, x2, _ = p["caja"]
    return cl.angulo_de_pixel((x1 + x2) / 2, ancho) + cl.DESFASE_DEG


def elegir(lista, ancho, error, dist):
    """La persona a seguir: la mas parecida a la anterior; si no hay anterior, la mas grande."""
    if error is None:
        return lista[0]

    def diferencia(q):
        c = abs(angulo(q, ancho) - error)
        if dist is not None and q["dist"] is not None:
            c += 30.0 * abs(q["dist"] - dist)       # 1 m de diferencia pesa como 30 deg
        return c
    return min(lista, key=diferencia)


def obstaculo_delante():
    """True si la lidar ve algo en el pasillo de delante del conejo a menos de FRENO_M."""
    if FRENO_M <= 0:
        return False
    vuelta, _ = cl.lidar.ultima()
    if vuelta is None:
        return False
    a, d = np.radians(vuelta[:, 0]), vuelta[:, 1]
    x, y = d * np.cos(a), d * np.sin(a)
    return bool(np.any((d >= cl.DIST_MIN_M) & (x > 0) & (x < FRENO_M) & (np.abs(y) < ANCHO_PASILLO_M / 2)))


def controlar(ruedas):
    """Con cada deteccion nueva de camara_lidar calcula el giro y el avance; aplica las ordenes al momento."""
    global estado
    ultima_lista = None     # camara_lidar crea una lista nueva en cada deteccion: asi se nota que hay datos
    ultima_vista = 0.0      # ultima vez que vio a la persona
    t_lista, hz = None, 0.0
    error = dist = None     # angulo (deg) y distancia (m) de la persona seguida, suavizados
    t_dist = 0.0
    centrado = avanzando = False
    giro = avance = 0
    situacion = "esperando detecciones"
    try:
        while True:
            time.sleep(0.02)
            with cl.candado:
                lista, imagen = cl.personas, cl.ultima_imagen
            with candado_ordenes:
                orden, dist_obj = ordenes["modo"], ordenes["dist"]
            ahora = time.monotonic()
            nueva = lista is not ultima_lista
            if nueva:
                ultima_lista = lista
                if t_lista is not None:
                    f = 1.0 / max(1e-3, ahora - t_lista)
                    hz = f if hz == 0 else 0.8 * hz + 0.2 * f
                t_lista = ahora

            if nueva and lista and imagen is not None:
                ancho = imagen.shape[1]
                p = elegir(lista, ancho, error, dist)
                a = angulo(p, ancho)
                error = a if error is None else SUAVIZADO * a + (1 - SUAVIZADO) * error
                if p["dist"] is not None:
                    dist = p["dist"] if dist is None else SUAVIZADO * p["dist"] + (1 - SUAVIZADO) * dist
                    t_dist = ahora
                elif ahora - t_dist > 0.5:
                    dist = None                          # la lidar lleva un rato sin medirla
                ultima_vista = ahora

                centrado = abs(error) < (ZONA_ARRANQUE_DEG if centrado else ZONA_MUERTA_DEG)
                giro = 0 if centrado else max(-GIRO_MAX, min(GIRO_MAX, GANANCIA * error))
                texto_giro = "centrado" if centrado else ("gira a la izq" if error > 0 else "gira a la der")

                avance, texto_avance = 0, ""
                if orden == "seguir":
                    if dist is None:
                        avanzando, texto_avance = False, "sin distancia de la lidar: no avanza"
                    else:
                        falta = dist - dist_obj
                        avanzando = falta > (0.0 if avanzando else DIST_TOLERANCIA_M)
                        if not avanzando:
                            texto_avance = "en distancia"
                        elif obstaculo_delante():
                            texto_avance = "obstaculo delante: no avanza"
                        else:
                            factor = max(0.0, 1.0 - abs(error) / ANGULO_AVANCE_DEG)
                            avance = max(VEL_MIN, min(VEL_MAX, GANANCIA_DIST * falta)) * factor
                            texto_avance = "avanza" if avance > 0 else "gira antes de avanzar"
                else:
                    avanzando = False
                situacion = texto_giro + (", " + texto_avance if texto_avance else "")
            elif ahora - ultima_vista > PERDIDA_S:
                error = dist = None
                centrado = avanzando = False
                giro = avance = 0
                situacion = "sin persona: parado"
            # si no: la perdio un instante o aun no hay deteccion nueva -> sigue con la ultima orden

            if orden != "seguir":
                avance = 0                                # "centrar" y "parar" cortan el avance al momento
            if orden == "parar":
                giro = 0
            g = -giro if INVERTIR_GIRO else giro
            v = -avance if INVERTIR_AVANCE else avance
            ruedas.mover(v - g, v + g)                    # g > 0 -> a la izquierda; v > 0 -> adelante

            izq, der = (ruedas.ultima or (0, 0))
            cabecera = f"[SEGUIR a {dist_obj:.2f} m]" if orden == "seguir" else f"[{orden.upper()}]"
            texto = f"{cabecera} {situacion}"
            texto += f"  |  error {error:+.1f} deg" if error is not None else "  |  error -"
            texto += f"  |  {dist:.2f} m" if dist is not None else "  |  sin distancia"
            texto += f"  |  ruedas izq {izq:+d} der {der:+d}  |  deteccion {hz:.1f} Hz"
            texto += "" if ruedas.bus else "  |  SIN MOTORES"
            with candado_estado:
                if (orden, situacion) != (estado["orden"], estado["modo"]):
                    print(texto)
                estado = {"orden": orden, "dist_objetivo_m": dist_obj, "modo": situacion,
                          "error_deg": None if error is None else round(error, 1),
                          "distancia_m": None if dist is None else round(dist, 2),
                          "giro": int(giro), "avance": int(avance), "izq": izq, "der": der,
                          "deteccion_hz": round(hz, 1), "motores": ruedas.bus is not None, "texto": texto}
    except Exception:
        traceback.print_exc()
        ruedas.parar()
        with candado_estado:
            estado = dict(estado, modo="ERROR", texto="ERROR en el control: ruedas paradas (mira la terminal)")
        print("ERROR en el control: ruedas paradas")


# ---- Web -----------------------------------------------------------------------------------
PAGINA = (b"<html><body style='margin:0;background:#000;color:#0c0;font:18px monospace'>"
          b"<div id='e' style='padding:6px 10px'>...</div>"
          b"<div style='display:flex;gap:8px;justify-content:center;align-items:flex-start'>"
          b"<img src='/video' style='max-width:66%;max-height:calc(100vh - 40px)'>"
          b"<img src='/lidar' style='max-width:33%;max-height:calc(100vh - 40px)'></div>"
          b"<script>setInterval(()=>fetch('/estado').then(r=>r.json())"
          b".then(d=>{document.getElementById('e').textContent=d.texto}).catch(()=>{}),300)</script>"
          b"</body></html>")


class Web(cl.Web):
    """La web de camara_lidar (/video, /lidar, /persona) + la orden a las ruedas (/estado)."""

    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(PAGINA)
        elif self.path == "/estado":
            with candado_estado:
                cuerpo = json.dumps(estado).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
        else:
            super().do_GET()


def salir(*_):
    raise SystemExit(0)


if __name__ == "__main__":
    ruedas = Ruedas(PUERTO_BUS, not SIN_MOTORES)
    ruedas.parar()
    signal.signal(signal.SIGTERM, salir)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, salir)       # se cae el SSH -> salir parando las ruedas
    cl.lidar.arrancar()
    for tarea in (cl.capturar, cl.detectar, cl.dibujar_lidar):
        threading.Thread(target=tarea, daemon=True).start()
    threading.Thread(target=controlar, args=(ruedas,), daemon=True).start()
    print(f"Centrando a la persona{' (SIN MOTORES)' if SIN_MOTORES else ''}. "
          f"Abre: http://{cl.mi_ip()}:{cl.PUERTO}   (Ctrl+C para salir)")
    threading.Thread(target=leer_terminal, daemon=True).start()
    try:
        ThreadingHTTPServer(("0.0.0.0", cl.PUERTO), Web).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # un segundo Ctrl+C ya no corta la parada
        ruedas.apagar()
        cl.lidar.parar()
        print("Ruedas y lidar paradas. Adios")
