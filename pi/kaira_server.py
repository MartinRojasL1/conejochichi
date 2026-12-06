"""kaira_server.py — Kaira en un solo programa (Raspberry Pi 5).

Junta lo que ya funcionaba por separado:
  - seguir a la persona con la camara + la lidar, las 2 ruedas y el motor que inclina la camara
    (el control de camara_lidar_call.py / 3_motor_camara.py; los sensores son los de camara_lidar.py)
  - avisar si la persona seguida se cae y no se levanta (camara_lidar_call.py)
  - soltar la pastilla con la cola a las horas programadas (pastilla_hora.py)
  - y una API para la app del iPhone (estado, tomas, historial, video)

Uso (en la misma carpeta: camara_lidar.py, motor_test.py, MobileNetSSD_deploy.prototxt y .caffemodel):
  python3 kaira_server.py                       en la Pi: lidar en /dev/ttyUSB0, motores por /dev/ttyAMA0
  python3 kaira_server.py /dev/ttyUSB1          lidar en otro puerto (mira con: ls /dev/ttyUSB*)
  python3 kaira_server.py --bus /dev/ttyACM0    motores por la placa Waveshare (USB)
  python3 kaira_server.py --sim                 sin motores ni servo de la cola (solo imprime); usa la
                                                camara y la lidar si las encuentra
  Sin lidar: gira hacia la persona pero no se acerca (no sabe a que distancia esta).
  Sin camara: imagen gris para la app, sin seguimiento ni caidas; las pastillas funcionan igual.
  Ctrl+C para salir. Las ruedas se paran solas, tambien si se cae el SSH.

API (puerto 8080):
  GET  /estado      {"estado", "persona", "hora", "proxima": {"nombre", "dosis", "hora"} | null, "movil",
                     "caida": {lo mismo que /alerta}, "seguimiento": {"orden", "modo", "distancia_m", ...}}
                    estado: ESPERANDO (no ve a nadie), SIGUIENDO (se mueve hacia ella), CERCA (la tiene
                    delante y esta quieto), PASTILLA (soltando una); y AVISO / PIPI del movil
  GET  /tomas       [{"id", "nombre", "dosis", "hora": "HH:MM", "activa"}, ...]
  POST /tomas       la lista entera de tomas (la app la reemplaza al guardar)
  GET  /historial   [{"fecha": "YYYY-MM-DD", "hora": "HH:MM", "nombre", "dosis", "origen"}, ...] (nuevas primero)
  POST /pastilla    soltar una pastilla ahora  (cuerpo opcional: {"id": "<id de la toma>"})
  GET  /video       video de la camara (MJPEG) con el recuadro de la persona
  GET  /foto        la ultima imagen (JPG)
  POST /instagram   {"abierta": true|false}  (lo manda el Atajo del iPhone al abrir/cerrar Instagram)
  POST /movil       {"limite": <segundos>}   tiempo maximo en Instagram antes del pipi
  GET  /alerta      aviso de caida: {"alerta", "id", "estado", "motivo", "en_suelo_s", "t_caida_s",
                    "angulo_deg", "distancia_m", "levantada", "hora"}
                    alerta = true desde que salta hasta que se confirma; id sube con cada alerta nueva.
                    La app pregunta cada 1-2 s (o mira "caida" en /estado): alerta y id nuevo -> notificar
  GET|POST /alerta/ok   confirma la alerta (alerta = false)
  POST /orden       movimiento desde la app, como los comandos de la terminal:
                    {"orden": "seguir"} {"orden": "seguir", "dist": 1.5} {"orden": "observar"} {"orden": "stop"}
                    {"orden": "lidar"} (solo lidar: lo mas cercano delante; otra vez = buscar de nuevo)
                    {"orden": "dist", "dist": 0.8}   -> responde "seguimiento" + "respuesta" (texto)

Aviso al movil por ntfy (opcional, tambien para las caidas): KAIRA_NTFY=<canal> python3 kaira_server.py
POST con el JSON de /alerta al saltar una caida (opcional):  ALERTA_URL=http://... python3 kaira_server.py

Comandos en la terminal mientras corre (para probar; la app no los necesita):
  observar | seguir | seguir 1.5 | lidar | lidar 1.5 | dist 0.8 | stop | cam 10 | cam auto
  alerta | alerta ok | alerta prueba | alerta 5 | salir | ayuda
Arranca en "stop" (ORDEN_INICIAL): motores desactivados; la camara, la lidar, las caidas y las pastillas
funcionan. "observar": gira y mueve la cabeza para no perder a la persona. "seguir": ademas se acerca.
"lidar": sigue solo con la lidar lo mas cercano delante (sin camara; no distingue personas de muebles).

Como se detecta una caida (los detalles y las pruebas, en camara_lidar_call.py):
  - "tumbada": el recuadro de la persona seguida pasa a ser ancho (ancho/alto >= RATIO_SUELO) poco
    despues de verla de pie.
  - "desaparecio": la persona de pie desaparece de la camara y en la lidar ya no estan sus piernas.
  - Si sigue en el suelo T_CAIDA_S -> alerta. Se cancela si la camara la ve de pie otra vez donde cayo.
  - Mientras hay una posible caida el conejo no avanza hacia la persona (solo gira para mirarla).
"""
import json
import math
import os
import signal
import sys
import threading
import time
import traceback
import uuid
import urllib.request
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

CARPETA = os.path.dirname(os.path.abspath(__file__))
PUERTO = 8080
ARCHIVO_TOMAS = os.path.join(CARPETA, "tomas.json")
ARCHIVO_HISTORIAL = os.path.join(CARPETA, "historial.json")
ANCHO_APP = 640                # ancho del video que se manda a la app (movil: menos Wi-Fi)

# ---- Seguimiento: ruedas (los valores de camara_lidar_call.py / 3_motor_camara.py) --------
WHEEL_LEFT, WHEEL_RIGHT = 2, 1   # como en seguir_persona.py: la izquierda es el ID 2
ORDEN_INICIAL = "stop"     # al arrancar: "stop" (motores desactivados), "observar" (gira y mueve la
                           #   cabeza, no avanza) o "seguir" (ademas se acerca)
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
USAR_SEGUIMIENTO_LIDAR = True   # si la camara la pierde, sigue con la posicion de la lidar
SALTO_MAX_DEG = 25.0       # solo acepta la de la lidar si esta a menos de 25 deg de la que seguia
LIDAR_SOLO_ANG_DEG = 30.0  # modo "lidar": al empezar sigue lo mas cercano dentro de +-30 deg...
LIDAR_SOLO_DIST_M = (0.4, 2.0)   # ...y entre 0,4 y 2 m (mas cerca suele ser el propio conejo)
LIDAR_PERDIDA_S = 1.5      # modo "lidar": si no la encuentra en este tiempo la da por perdida (escribir lidar)
PERIODO_DETECCION = 0.1    # s entre detecciones (camara_lidar usa 0.3; mas rapido = control mas fino)
CONFIANZA_MIN = 0.5        # minimo de MobileNet para contar como persona (a alguien tumbado lo ve peor: 0.4)
# ---- Camara (tercer motor: STS3215 en modo posicion que inclina la camara arriba/abajo) ----
CAM_ID = 3                 # ID del servo de la camara en el bus
TILT_LIMITE_DEG = 15.0     # recorrido maximo arriba y abajo desde el centro (+-15 deg)
TILT_CENTRO = 2048         # posicion del servo con la camara recta (tras --fijar-centro es 2048)
INVERTIR_TILT = False      # True si con "cam 10" la camara mira hacia abajo
TILT_GANANCIA = 0.5        # fraccion del error vertical que corrige en cada deteccion (1 = todo de golpe)
TILT_ZONA_MUERTA_DEG = 3.0 # con la persona a menos de +-3 deg del centro vertical no se mueve (evita temblores)
TILT_OBJETIVO_Y = 0.35     # punto del recuadro que se centra: 0 = arriba (cabeza), 0.5 = centro del cuerpo
TILT_VOLVER_S = 3.0        # sin persona durante este tiempo -> vuelve al centro (0 = se queda donde esta)
TILT_VELOCIDAD = 400       # velocidad del servo al moverse (unidades del servo; menos = imagen mas estable)
TILT_ACEL = 20             # aceleracion del servo (0-254; menos = arranca y frena mas suave)
TILT_MARGEN_DEG = 10.0     # al arrancar, si esta mas lejos del centro que el limite + esto, no se mueve
PASOS_POR_GRADO = 4096 / 360.0   # STS3215: 4096 posiciones por vuelta
REG_GOAL_POS = 42          # registro de la posicion objetivo (2 bytes)
# ---- Caidas (SIN PROBAR con personas reales: ajustar con camara_lidar_call.py) -----------
T_CAIDA_S = 10.0           # s en el suelo sin levantarse -> ALERTA (se cambia en marcha con: alerta 5)
RATIO_SUELO = 1.3          # ancho/alto del recuadro >= esto -> tumbada (de pie ~0.3-0.6, sentada ~0.7-1)
RATIO_DE_PIE = 0.9         # ancho/alto <= esto -> de pie
CONFIRMAR_N = 3            # detecciones seguidas para dar por buena una caida (o que se levanto)
VENTANA_DE_PIE_S = 5.0     # solo es caida si la vio de pie hace menos de esto (0 = tambien si ya estaba tumbada)
MARGEN_ARRIBA = 0.02       # recuadro pegado al borde de arriba (cortado): su proporcion no vale
USAR_DESAPARICION = True   # False: solo cuenta "tumbada" (recuadro ancho), nunca "desaparecio"
DESAPARECE_S = 3.0         # "desaparecio": la perdio menos de 3 s despues de verla de pie
BORDE_REL = 0.08           # recuadro a menos del 8 % del borde izq/der: pudo salir andando -> no cuenta
RADIO_SITIO_M = 0.6        # en la lidar: busca sus piernas a menos de esto de donde estaba
PUNTOS_MIN_SITIO = 3       # menos puntos de la lidar ahi -> "no hay nada"
ANCHO_TUMBADO_M = 0.6      # puntos de la lidar ahi que ocupan mas que esto -> cuerpo tumbado (piernas ~0.3)
ANG_SITIO_DEG = 20.0       # "se levanta" = de pie a menos de 20 deg de donde estaba en el suelo...
DIST_SITIO_M = 0.8         # ...y a menos de 0.8 m (si la lidar mide las dos distancias)
ALERTA_URL = os.environ.get("ALERTA_URL", "")    # vacio = sin POST
# ---- Cola + dispensador (los mismos valores que en pastilla_hora.py) ------------------
PIN_COLA = 12
COLA_ABAJO = 0
COLA_ARRIBA = 90
TIEMPO_ARRIBA = 0.6

candado = threading.Lock()
estado = {"estado": "ESPERANDO", "persona": False}
ultima_foto = None
caja = None                        # recuadro de la persona seguida (para dibujarlo en el video)
ocupado = threading.Event()        # activo mientras suelta una pastilla: las ruedas no se mueven

# ---- Tiempo en Instagram (Atajo del iPhone -> POST /instagram) ------------------------
NTFY_CANAL = os.environ.get("KAIRA_NTFY", "")   # vacio = sin avisos por ntfy
movil = {"desde": None, "limite": 300}          # desde = time.time() al abrir Instagram

# ---- Argumentos (antes de importar camara_lidar, que lee el puerto de la lidar de sys.argv[1]) ----
_args = sys.argv[1:]
SIM = "--sim" in _args
if SIM:
    _args.remove("--sim")
PUERTO_BUS = None
if "--bus" in _args:
    _k = _args.index("--bus")
    if _k + 1 >= len(_args):
        sys.exit("Falta el puerto despues de --bus (ejemplo: --bus /dev/ttyACM0)")
    PUERTO_BUS = _args[_k + 1]
    del _args[_k:_k + 2]
sys.argv = sys.argv[:1] + _args[:1]

if not SIM:
    from motor_test import STSBus   # noqa: E402

try:
    import camara_lidar as cl       # noqa: E402  (al importarlo abre la camara y carga MobileNet)
except (SystemExit, Exception) as e:   # sin camara hace sys.exit; sin el modelo, cv2.error
    print(f"[camara] no disponible ({e}). Sin seguimiento ni caidas; las pastillas y la app funcionan")
    cl = None
else:
    cl.PERIODO_DETECCION = PERIODO_DETECCION
    cl.CONFIANZA_MIN = CONFIANZA_MIN


# =========================================================================== hardware
class Ruedas:
    """Las dos ruedas. Arrancan desactivadas (sin par: no se mueven); activar() al pasar a observar o
    seguir, desactivar() con stop. Con --sin-motores no abre el bus y solo apunta las ordenes."""

    def __init__(self, puerto, activas):
        self.candado = threading.Lock()
        self.apagadas = False
        self.par = False            # True = ruedas con par (observar / seguir); False = sueltas (stop)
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

    def mover(self, izq, der, forzar=False):
        """Velocidad de cada rueda (+ = hacia delante). Solo escribe en el bus si cambia (o cada 1 s).
        Desactivadas (stop) no manda nada."""
        izq, der = int(izq), int(der)
        with self.candado:
            if self.apagadas or not self.par:
                return
            if not forzar and (izq, der) == self.ultima and time.monotonic() - self.t_envio < 1.0:
                return
            if self.bus:
                self.bus.set_speed(WHEEL_LEFT, izq)
                self.bus.set_speed(WHEEL_RIGHT, -der)   # la derecha va montada al reves (motor_test drive)
            self.ultima, self.t_envio = (izq, der), time.monotonic()

    def parar(self):
        self.mover(0, 0, forzar=True)

    def activar(self):
        """Da par a las ruedas, paradas (al pasar a observar o seguir)."""
        with self.candado:
            if self.apagadas or self.par:
                return
            if self.bus:
                for sid in (WHEEL_LEFT, WHEEL_RIGHT):
                    self.bus.set_speed(sid, 0)
                    self.bus.torque(sid, True)
            self.par, self.ultima, self.t_envio = True, (0, 0), time.monotonic()

    def desactivar(self):
        """Velocidad 0 y sin par: las ruedas no se mueven (stop y al arrancar)."""
        with self.candado:
            self.par = False
            self._soltar()

    def apagar(self):
        """Para las ruedas y bloquea cualquier orden posterior (al salir).
        Primero bloquea y despues manda el 0: al reves, el control colaba otra velocidad justo despues
        del 0 y las ruedas seguian girando hasta quitar la bateria (el STS3215 guarda la ultima velocidad)."""
        with self.candado:
            self.apagadas = True
            self.par = False
            if self.bus:
                try:
                    self._soltar()
                finally:
                    self.bus.ser.close()

    def _soltar(self):
        """Con el candado cogido: manda el 0 dos veces (por si se pierde un paquete) y quita el par."""
        self.ultima = (0, 0)
        if self.bus:
            try:
                for _ in range(2):
                    for sid in (WHEEL_LEFT, WHEEL_RIGHT):
                        self.bus.set_speed(sid, 0)
                for sid in (WHEEL_LEFT, WHEEL_RIGHT):
                    self.bus.torque(sid, False)          # sin par: la rueda queda suelta
            except Exception as e:
                print("AVISO: no pude parar las ruedas por el bus:", e)


class Camara:
    """Inclina la camara con el STS3215 CAM_ID en modo posicion. Usa el mismo bus y candado que Ruedas
    (solo puede haber un programa escribiendo en el bus). Sin bus (--sin-motores) solo apunta el angulo."""

    def __init__(self, ruedas):
        self.ruedas = ruedas
        self.angulo = 0.0           # deg pedidos, + = arriba, siempre dentro de +-TILT_LIMITE_DEG
        self.enviada = None         # ultima posicion escrita en el servo
        self.activa = ruedas.bus is not None
        self.aviso = ""             # por que esta desactivada (para la web)
        if not self.activa:
            return
        bus = ruedas.bus
        pos = modo = None
        for _ in range(5):          # con la resistencia de 1 kOhm leer a veces falla: reintenta
            pos, _, _, modo = bus.info(CAM_ID)
            if pos is not None and modo is not None:
                break
            time.sleep(0.05)
        margen = (TILT_LIMITE_DEG + TILT_MARGEN_DEG) * PASOS_POR_GRADO
        if pos is None or modo is None:
            self.desactivar(f"la camara (ID {CAM_ID}) no responde. Revisa con: python3 motor_test.py scan")
        elif modo != "servo":
            self.desactivar(f"la camara (ID {CAM_ID}) esta en modo {modo}, tiene que estar en modo posicion: "
                            f"python3 -c \"from motor_test import STSBus; STSBus().write_eeprom({CAM_ID}, 33, [0])\"")
        elif abs(pos - TILT_CENTRO) > margen:
            self.desactivar(f"la camara esta en la posicion {pos}, a {(pos - TILT_CENTRO) / PASOS_POR_GRADO:+.0f} deg "
                            f"del centro ({TILT_CENTRO}): no la muevo para no forzarla. Con la camara recta: "
                            f"python3 camara_lidar_call.py --fijar-centro")
        else:
            with ruedas.candado:
                bus.write(CAM_ID, REG_GOAL_POS, [pos & 0xFF, pos >> 8])   # al activar el par no salta
                bus.write(CAM_ID, 41, [TILT_ACEL])                          # 41 = aceleracion
                bus.write(CAM_ID, 46, [TILT_VELOCIDAD & 0xFF, TILT_VELOCIDAD >> 8])   # 46 = velocidad
                bus.torque(CAM_ID, True)
            signo = -1 if INVERTIR_TILT else 1
            self.angulo = max(-TILT_LIMITE_DEG, min(TILT_LIMITE_DEG, signo * (pos - TILT_CENTRO) / PASOS_POR_GRADO))
            self.enviada = pos
            print(f"Camara ID {CAM_ID}: posicion {pos} ({self.angulo:+.1f} deg). Se queda ahi hasta observar o seguir")

    def desactivar(self, motivo):
        self.activa = False
        self.aviso = "camara quieta: " + motivo
        print("AVISO: " + self.aviso)

    def mover(self, angulo):
        """Lleva la camara a 'angulo' (deg, + = arriba), recortado a +-TILT_LIMITE_DEG."""
        self.angulo = max(-TILT_LIMITE_DEG, min(TILT_LIMITE_DEG, angulo))
        signo = -1 if INVERTIR_TILT else 1
        pos = int(round(TILT_CENTRO + signo * self.angulo * PASOS_POR_GRADO))
        if not self.activa or pos == self.enviada:
            return
        with self.ruedas.candado:
            if self.ruedas.apagadas:
                return
            self.ruedas.bus.write(CAM_ID, REG_GOAL_POS, [pos & 0xFF, pos >> 8])
        self.enviada = pos


def angulo_vertical(v, ancho, alto):
    """Fila de la imagen -> angulo vertical visto desde la camara (deg, + = por encima del centro).
    Pixeles cuadrados: la misma focal que en horizontal (F_REL de camara_lidar, modelo pinhole)."""
    f = cl.F_REL * ancho
    cy = getattr(cl, "CY_REL", 0.5) * alto      # con la ventana del ojo el centro no es la mitad
    return math.degrees(math.atan((cy - v) / f))


class Cola:
    """Servo pequeno de la cola (suelta la pastilla). En --sim, o si no arranca, solo imprime."""

    def __init__(self):
        self.servo = None
        if SIM:
            print("[hw] SIMULADO: ni ruedas ni servo de la cola")
            return
        try:
            from gpiozero import AngularServo
            self.servo = AngularServo(PIN_COLA, min_angle=0, max_angle=180,
                                      min_pulse_width=0.0005, max_pulse_width=0.0025)
        except Exception as e:
            print(f"[cola] no disponible ({e}): las pastillas solo se imprimen")
            return
        self.mover(COLA_ABAJO)

    def mover(self, angulo):
        if self.servo is None:
            print(f"[hw] cola {angulo}")
            time.sleep(0.5)
            return
        self.servo.angle = angulo
        time.sleep(0.5)
        self.servo.detach()

    def soltar_pastilla(self):
        self.mover(COLA_ARRIBA)
        time.sleep(TIEMPO_ARRIBA)
        self.mover(COLA_ABAJO)


ruedas = camara_motor = cola = None     # se crean al arrancar (abajo, en __main__)


# =========================================================================== tomas e historial
def leer_json(ruta, por_defecto):
    try:
        with open(ruta, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return por_defecto


def guardar_json(ruta, datos):
    temporal = ruta + ".tmp"
    with open(temporal, "w", encoding="utf-8") as f:
        json.dump(datos, f, ensure_ascii=False, indent=2)
    os.replace(temporal, ruta)                 # así nunca queda un archivo a medias


tomas = leer_json(ARCHIVO_TOMAS, [
    {"id": "ejemplo", "nombre": "Vitamina D", "dosis": "1 pastilla", "hora": "09:00", "activa": True},
])
historial = leer_json(ARCHIVO_HISTORIAL, [])


def validar_tomas(lista):
    """Comprueba lo que manda la app. Lanza ValueError con un mensaje claro si algo está mal."""
    if not isinstance(lista, list) or len(lista) > 10:
        raise ValueError("Up to 10 doses")
    limpias = []
    for t in lista:
        nombre = str(t.get("nombre", "")).strip()[:40]
        dosis = str(t.get("dosis", "")).strip()[:40]
        h, m = (int(x) for x in str(t.get("hora", "")).split(":"))
        if not nombre:
            raise ValueError("Every dose needs a name")
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError(f"Invalid time for {nombre}")
        limpias.append({"id": str(t.get("id") or uuid.uuid4().hex[:8]), "nombre": nombre,
                        "dosis": dosis, "hora": f"{h:02d}:{m:02d}", "activa": bool(t.get("activa", True))})
    return limpias


def proxima_toma():
    ahora = datetime.now()
    mejor = None
    for t in tomas:
        if not t["activa"]:
            continue
        h, m = (int(x) for x in t["hora"].split(":"))
        cuando = ahora.replace(hour=h, minute=m, second=0, microsecond=0)
        if cuando <= ahora:
            cuando += timedelta(days=1)
        if mejor is None or cuando < mejor[0]:
            mejor = (cuando, t)
    return None if mejor is None else {k: mejor[1][k] for k in ("nombre", "dosis", "hora")}


def dar_pastilla(toma=None, origen="app"):
    """Para las ruedas, suelta la pastilla y lo apunta en el historial. Devuelve False si ya estaba ocupada."""
    if ocupado.is_set():
        return False
    ocupado.set()
    try:
        with candado:
            estado["estado"] = "PASTILLA"
        ruedas.parar()
        nombre = toma["nombre"] if toma else "Pastilla"
        print(f"[kaira] soltando: {nombre} ({origen})")
        cola.soltar_pastilla()
        ahora = datetime.now()
        with candado:
            historial.insert(0, {"fecha": ahora.strftime("%Y-%m-%d"), "hora": ahora.strftime("%H:%M"),
                                 "nombre": nombre, "dosis": toma["dosis"] if toma else "",
                                 "origen": origen})
            del historial[100:]
            guardar_json(ARCHIVO_HISTORIAL, historial)
        return True
    finally:
        ocupado.clear()


def vigilar_reloj():
    """Cada segundo: si es la hora de una toma activa, la da (una vez por minuto)."""
    dadas = set()
    while True:
        ahora = datetime.now()
        minuto = ahora.strftime("%Y-%m-%d %H:%M")
        with candado:
            pendientes = [t for t in tomas if t["activa"] and t["hora"] == ahora.strftime("%H:%M")
                          and (t["id"], minuto) not in dadas]
        for t in pendientes:
            dadas.add((t["id"], minuto))
            dar_pastilla(t, origen="horario")
        time.sleep(1)


def estado_movil():
    """(segundos en Instagram, limite, estado forzado o None). Aviso a mitad de tiempo, como mucho 1 min antes."""
    with candado:
        desde, limite = movil["desde"], movil["limite"]
    if desde is None:
        return 0, limite, None
    segundos = int(time.time() - desde)
    antes = min(60, round(limite / 2))
    if segundos >= limite:
        return segundos, limite, "PIPI"
    if segundos >= limite - antes:
        return segundos, limite, "AVISO"
    return segundos, limite, None


def avisar(texto):
    if not NTFY_CANAL:
        return
    try:
        urllib.request.urlopen(urllib.request.Request(
            f"https://ntfy.sh/{NTFY_CANAL}", data=texto.encode(), headers={"Title": "Kaira"}), timeout=5)
    except Exception as e:
        print("[ntfy] no se pudo avisar:", e)


def vigilar_movil():
    """Cada segundo: avisa por ntfy al entrar en AVISO y en PIPI (una vez por cada sesión de Instagram)."""
    avisado = None
    while True:
        segundos, limite, forzado = estado_movil()
        if forzado is None:
            avisado = None
        elif forzado != avisado:
            avisado = forzado
            print(f"[movil] {forzado} ({segundos}/{limite} s)")
            avisar("I'm going to pee in a moment! Close Instagram." if forzado == "AVISO" else "Kaira is peeing! Put Instagram away.")
        time.sleep(1)


# =========================================================================== caidas
def lidar_sitio(vuelta, angulo_deg, dist_m):
    """Que ve la lidar a menos de RADIO_SITIO_M de (angulo, distancia):
    ("nada" | "ancho" | "piernas", puntos, tamano_m). tamano = la mayor distancia entre dos puntos."""
    a, d = np.radians(vuelta[:, 0]), vuelta[:, 1]
    x, y = d * np.cos(a), d * np.sin(a)
    x0, y0 = dist_m * math.cos(math.radians(angulo_deg)), dist_m * math.sin(math.radians(angulo_deg))
    m = (np.hypot(x - x0, y - y0) <= RADIO_SITIO_M) & (d >= cl.DIST_MIN_M) & (d <= cl.DIST_MAX_M)
    n = int(m.sum())
    if n < PUNTOS_MIN_SITIO:
        return "nada", n, 0.0
    px, py = x[m], y[m]
    tam = float(np.max(np.hypot(px[:, None] - px[None, :], py[:, None] - py[None, :])))
    return ("ancho" if tam >= ANCHO_TUMBADO_M else "piernas"), n, tam


def avisar_fuera(datos):
    """Push por ntfy y/o POST a ALERTA_URL (en segundo plano: si no hay internet no frena el control)."""
    def enviar():
        if NTFY_CANAL:
            d = f" {datos['distancia_m']:.1f} m from Kaira" if datos["distancia_m"] is not None else ""
            texto = ("TEST fall alert" if datos["motivo"] == "prueba" else
                     f"Possible fall! On the floor for {datos['en_suelo_s'] or 0:.0f} s without getting up{d}.")
            try:
                urllib.request.urlopen(urllib.request.Request(
                    f"https://ntfy.sh/{NTFY_CANAL}", data=texto.encode(),
                    headers={"Title": "Kaira: fall", "Priority": "urgent", "Tags": "rotating_light"}), timeout=5)
                print("[alerta] push enviado por ntfy")
            except Exception as e:
                print("[alerta] ntfy no se pudo avisar:", e)
        if ALERTA_URL:
            try:
                urllib.request.urlopen(urllib.request.Request(
                    ALERTA_URL, data=json.dumps(datos).encode(),
                    headers={"Content-Type": "application/json"}), timeout=5)
                print(f"[alerta] POST enviado a {ALERTA_URL}")
            except Exception as e:
                print(f"[alerta] POST a {ALERTA_URL} fallo:", e)
    if NTFY_CANAL or ALERTA_URL:
        threading.Thread(target=enviar, daemon=True).start()


class Caidas:
    """Estado de la deteccion de caidas de la persona seguida: normal -> posible_caida -> caida.
    observar() con cada deteccion nueva, tick() en cada vuelta del control, datos() para la web/app."""

    def __init__(self):
        self.candado = threading.Lock()
        self.t_caida = T_CAIDA_S
        self.estado, self.motivo = "normal", None
        self.t_inicio = None        # desde cuando esta en el suelo
        self.sitio = None           # (angulo_deg, distancia_m | None) donde esta en el suelo
        self.t_de_pie = None        # ultima vez que la vio de pie
        self.de_pie = None          # (angulo_deg, distancia_m | None, cerca_del_borde, lidar ahi) de esa vez
        self.n_suelo = self.n_pie = self.n_desaparece = 0
        self.t_primero_suelo = self.t_ultimo_suelo = None
        self.ratio = None           # ancho/alto del ultimo recuadro (para la web)
        self.lidar = None           # lo ultimo que vio la lidar donde estaba ("nada", "ancho", "piernas")
        self.alerta, self.id, self.hora, self.levantada = False, 0, None, False

    # -- llamadas desde el control --
    def observar(self, ahora, persona, ancho, alto, vuelta, lidar_la_sigue=False):
        """persona = {"caja", "angulo", "dist"} de la persona seguida, o None si la camara no ve a nadie.
        lidar_la_sigue: (sin persona) camara_lidar la sigue con la lidar, se esta moviendo."""
        with self.candado:
            if persona is None:
                self.ratio = None
                self._sin_persona(ahora, vuelta, lidar_la_sigue)
                return
            x1, y1, x2, y2 = persona["caja"]
            ang, dist = persona["angulo"], persona["dist"]
            self.ratio = ratio = (x2 - x1) / max(1, y2 - y1)
            suelo = ratio >= RATIO_SUELO and y1 > MARGEN_ARRIBA * alto
            de_pie = ratio <= RATIO_DE_PIE
            self.n_desaparece = 0
            if self.estado == "normal":
                if de_pie:
                    borde = x1 <= BORDE_REL * ancho or x2 >= (1 - BORDE_REL) * ancho
                    # lo que ve la lidar donde esta de pie: si ya es "ancho" (pared o mueble detras, la lidar
                    # no le dio en las piernas), luego "ancho" no puede contar como cuerpo tumbado
                    ahi = lidar_sitio(vuelta, ang, dist)[0] if vuelta is not None and dist is not None else None
                    self.t_de_pie, self.de_pie = ahora, (ang, dist, borde, ahi)
                    self.n_suelo = 0
                elif suelo:
                    if self.t_ultimo_suelo is None or ahora - self.t_ultimo_suelo > 2.0:
                        self.n_suelo = 0               # recuadros anchos sueltos de hace rato: no suman
                    if self.n_suelo == 0:
                        self.t_primero_suelo = ahora
                    self.n_suelo += 1
                    self.t_ultimo_suelo = ahora
                    if self.n_suelo >= CONFIRMAR_N and self._cayo_de_pie(self.t_primero_suelo):
                        # distancia: la de cuando estaba de pie. Tumbada por debajo del plano de la lidar,
                        # lo que mide la lidar en su recuadro es la pared de detras
                        self._empezar(self.t_primero_suelo, "tumbada", ang,
                                      self.de_pie[1] if self.de_pie and self.de_pie[1] is not None else dist)
                else:
                    self.n_suelo = 0                   # sentada o agachada: ni de pie ni en el suelo
            else:
                if suelo:                                # el angulo sigue el giro del conejo; la
                    self.sitio = (ang, self.sitio[1] if self.sitio else None)   # distancia no (ver arriba)
                    self.n_pie = 0
                elif de_pie and self._cerca_del_sitio(ang, dist):
                    self.n_pie += 1
                    if self.n_pie >= CONFIRMAR_N:
                        self._levantarse()
                else:
                    self.n_pie = 0

    def _sin_persona(self, ahora, vuelta, lidar_la_sigue):
        """La camara no ve a nadie: mira si la persona de pie acaba de desaparecer (caida no detectada)."""
        if (self.estado != "normal" or not USAR_DESAPARICION or self.t_de_pie is None
                or ahora - self.t_de_pie > DESAPARECE_S):
            self.n_desaparece = 0
            return
        ang, dist, borde, ahi_de_pie = self.de_pie
        if borde or dist is None or vuelta is None:      # sin la lidar no se puede saber: no cuenta
            self.n_desaparece = 0
            return
        self.lidar = lidar_sitio(vuelta, ang, dist)
        if (self.lidar[0] == "piernas" or (self.lidar[0] == "nada" and lidar_la_sigue)
                or (self.lidar[0] == "ancho" and ahi_de_pie == "ancho")):
            self.n_desaparece = 0                         # sus piernas siguen ahi, se fue andando, o lo ancho
            return                                        #   ya estaba (pared o mueble)
        self.n_desaparece += 1
        if self.n_desaparece >= CONFIRMAR_N:
            self._empezar(self.t_de_pie, "desaparecio", ang, dist)

    def tick(self, ahora):
        """Pasa a "caida" (y avisa) cuando lleva t_caida segundos en el suelo."""
        datos = None
        with self.candado:
            if self.estado == "posible_caida" and ahora - self.t_inicio >= self.t_caida:
                self.estado = "caida"
                datos = self._disparar(ahora)
        if datos:
            print(f"\a\n*** ALERTA {datos['id']}: CAIDA. Lleva {datos['en_suelo_s']:.0f} s en el suelo "
                  f"({datos['motivo']}). La app la ve en /alerta. Para confirmar: alerta ok ***\n")
            avisar_fuera(datos)

    def bloquea_avance(self):
        with self.candado:
            return self.estado != "normal"

    # -- llamadas desde la terminal / la web --
    def confirmar(self):
        with self.candado:
            self.alerta = self.levantada = False
            if self.estado != "normal":
                self._a_normal()
                self.t_de_pie = None                    # para otra alerta: verla de pie y que vuelva a caer
            return self._datos(time.monotonic())

    def prueba(self):
        """Alerta falsa al momento (para que la app pruebe la integracion)."""
        ahora = time.monotonic()
        with self.candado:
            self.estado, self.motivo = "caida", "prueba"
            self.t_inicio, self.sitio = ahora - self.t_caida, None
            datos = self._disparar(ahora)
        print(f"ALERTA {datos['id']} de PRUEBA activa en /alerta. Para quitarla: alerta ok")
        avisar_fuera(datos)
        return datos

    def cambiar_tiempo(self, s):
        with self.candado:
            self.t_caida = s

    def datos(self):
        with self.candado:
            return self._datos(time.monotonic())

    def resumen(self):
        """Texto corto para la barra de la web y la terminal."""
        with self.candado:
            r = f"ratio {self.ratio:.2f}" if self.ratio is not None else "ratio -"
            if self.estado == "posible_caida":
                t = f"POSIBLE CAIDA ({self.motivo}) {time.monotonic() - self.t_inicio:.0f}/{self.t_caida:.0f} s"
            elif self.estado == "caida":
                t = f"CAIDA ({self.motivo}): ALERTA {self.id}"
            else:
                t = "caida: no"
            if self.alerta and self.estado != "caida":
                t += f"  [ALERTA {self.id} sin confirmar]"
            return f"{t}, {r}"

    # -- internas (con el candado ya cogido) --
    def _cayo_de_pie(self, t):
        if VENTANA_DE_PIE_S <= 0:
            return True
        return self.t_de_pie is not None and t - self.t_de_pie <= VENTANA_DE_PIE_S

    def _cerca_del_sitio(self, ang, dist):
        if self.sitio is None:
            return True
        if abs(ang - self.sitio[0]) > ANG_SITIO_DEG:
            return False
        return dist is None or self.sitio[1] is None or abs(dist - self.sitio[1]) <= DIST_SITIO_M

    def _empezar(self, t_inicio, motivo, ang, dist):
        self.estado, self.motivo = "posible_caida", motivo
        self.t_inicio, self.sitio = t_inicio, (ang, dist)
        self.n_suelo = self.n_pie = self.n_desaparece = 0
        d = f"{dist:.2f} m" if dist is not None else "sin distancia"
        print(f"[caida] POSIBLE CAIDA ({motivo}) a {ang:+.0f} deg, {d}. Alerta en {self.t_caida:.0f} s si no se levanta")

    def _levantarse(self):
        if self.estado == "caida" and self.alerta:
            self.levantada = True
        print(f"[caida] se ha levantado ({self.estado} -> normal)")
        self._a_normal()

    def _a_normal(self):
        self.estado, self.motivo, self.t_inicio, self.sitio = "normal", None, None, None
        self.n_suelo = self.n_pie = self.n_desaparece = 0

    def _disparar(self, ahora):
        self.id += 1
        self.alerta, self.levantada = True, False
        self.hora = datetime.now().isoformat(timespec="seconds")
        return self._datos(ahora)

    def _datos(self, ahora):
        en_suelo = None if self.t_inicio is None else round(ahora - self.t_inicio, 1)
        return {"alerta": self.alerta, "id": self.id, "estado": self.estado, "motivo": self.motivo,
                "en_suelo_s": en_suelo, "t_caida_s": self.t_caida,
                "angulo_deg": None if self.sitio is None else round(self.sitio[0], 1),
                "distancia_m": None if self.sitio is None or self.sitio[1] is None else round(self.sitio[1], 2),
                "levantada": self.levantada, "hora": self.hora}


caidas = Caidas()


class LidarSolo:
    """Modo "lidar": sigue, solo con la lidar, lo que tenia mas cerca delante al escribir "lidar".
    Sirve aunque la camara no vea nada (o no este conectada). No distingue personas de muebles: si la
    persona pasa muy cerca de una silla, puede quedarse con la silla."""

    def __init__(self):
        self.candado = threading.Lock()
        self.buscar = False
        self.objetivo = None        # (angulo_deg, distancia_m)
        self.t_visto = 0.0
        self.avisado = False

    def pedir(self):
        """Busca de nuevo lo mas cercano delante (comando lidar)."""
        with self.candado:
            self.buscar, self.objetivo, self.avisado = True, None, False

    def soltar(self):
        with self.candado:
            self.buscar, self.objetivo = False, None

    def paso(self, vuelta, ahora):
        """Con cada vuelta nueva de la lidar: {"angulo", "dist", "fuente"} de lo que sigue, o None."""
        with self.candado:
            if self.buscar:
                o = cl.objeto_delante(vuelta, LIDAR_SOLO_ANG_DEG, *LIDAR_SOLO_DIST_M)
                if o is None:
                    if not self.avisado:
                        print(f"[lidar] no veo nada delante (entre {LIDAR_SOLO_DIST_M[0]} y {LIDAR_SOLO_DIST_M[1]} m, "
                              f"+-{LIDAR_SOLO_ANG_DEG:.0f} deg): ponte delante")
                        self.avisado = True
                    return None
                self.buscar, self.objetivo, self.t_visto = False, (o[0], o[1]), ahora
                print(f"[lidar] sigo a lo que hay a {o[0]:+.0f} deg y {o[1]:.2f} m")
            if self.objetivo is None:
                return None
            r = cl.seguir_con_lidar(vuelta, *self.objetivo)
            if r is None:
                if ahora - self.t_visto > LIDAR_PERDIDA_S:
                    self.objetivo = None
                    print("[lidar] la he perdido: me paro. Ponte delante y escribe: lidar")
                return None
            self.objetivo, self.t_visto = (r[0], r[1]), ahora
            return {"angulo": r[0], "dist": r[1], "fuente": "lidar"}


lidar_solo = LidarSolo()


# =========================================================================== ordenes desde la terminal
AYUDA = (f"Comandos (escribe y pulsa Enter):\n"
         f"  observar      giro y muevo la cabeza para no perderla; no avanzo\n"
         f"  seguir        lo mismo y me acerco a la persona hasta {DIST_OBJETIVO_M:.1f} m\n"
         f"  seguir 1.5    lo mismo, a 1.5 m\n"
         f"  lidar         sigo lo mas cercano delante solo con la lidar (sin camara); lidar 1.5 = a 1,5 m\n"
         f"  dist 0.8      cambia la distancia sin cambiar de modo\n"
         f"  stop          motores desactivados (modo al arrancar); camara, lidar y caidas siguen\n"
         f"  cam 10        camara fija a +10 deg (+ = arriba, max. +-{TILT_LIMITE_DEG:.0f})\n"
         f"  cam auto      la camara vuelve a seguir a la persona\n"
         f"  alerta        estado de la deteccion de caidas\n"
         f"  alerta ok     confirma la alerta (como /alerta/ok)\n"
         f"  alerta prueba alerta falsa al momento, para probar la app\n"
         f"  alerta 5      alerta tras 5 s en el suelo (ahora {T_CAIDA_S:.0f} s)\n"
         f"  salir         para las ruedas y cierra el programa (como Ctrl+C)\n"
         f"  ayuda         esta lista")
SINONIMOS = {"sigue": "seguir", "follow": "seguir", "observa": "observar", "mirar": "observar",
             "centrar": "observar", "centra": "observar", "parar": "stop", "para": "stop",
             "quieto": "stop", "detener": "stop", "exit": "salir", "quit": "salir", "distancia": "dist",
             "camara": "cam", "tilt": "cam", "caida": "alerta"}
candado_ordenes = threading.Lock()
ordenes = {"modo": ORDEN_INICIAL, "dist": DIST_OBJETIVO_M, "cam": None}   # cam: None = sigue a la persona
seguimiento = {"orden": ORDEN_INICIAL, "modo": "arrancando", "error_deg": None, "distancia_m": None,
               "izq": 0, "der": 0, "tilt_deg": 0.0, "camara": "auto", "aviso_camara": "",
               "deteccion_hz": 0.0, "lidar_hz": 0.0, "motores": not SIM, "texto": "arrancando"}


def ejecutar_cam(partes):
    """Comando "cam": angulo fijo para la camara o "auto"."""
    if len(partes) < 2:
        return "Escribe el angulo (cam 10, cam -5, cam 0) o: cam auto"
    if partes[1] == "auto":
        with candado_ordenes:
            ordenes["cam"] = None
        return "CAMARA: sigue a la persona"
    try:
        a = float(partes[1])
    except ValueError:
        return f"No entiendo '{partes[1]}': escribe los grados (cam 10) o: cam auto"
    recortado = max(-TILT_LIMITE_DEG, min(TILT_LIMITE_DEG, a))
    with candado_ordenes:
        ordenes["cam"] = recortado
    aviso = f"  (recortado al limite de +-{TILT_LIMITE_DEG:.0f} deg)" if recortado != a else ""
    return f"CAMARA: fija a {recortado:+.1f} deg{aviso}. Para volver a seguir: cam auto"


def ejecutar_alerta(partes):
    """Comando "alerta": estado, ok, prueba o tiempo en el suelo."""
    if len(partes) < 2:
        return f"{caidas.resumen()}\n{json.dumps(caidas.datos())}"
    if partes[1] == "ok":
        caidas.confirmar()
        return "ALERTA confirmada (alerta = false)"
    if partes[1] == "prueba":
        caidas.prueba()
        return ""
    try:
        s = float(partes[1])
    except ValueError:
        return "Escribe: alerta | alerta ok | alerta prueba | alerta <segundos>"
    if not 1 <= s <= 600:
        return "El tiempo tiene que estar entre 1 y 600 s"
    caidas.cambiar_tiempo(s)
    return f"Alerta tras {s:.0f} s en el suelo"


def ejecutar(linea):
    """Aplica un comando de la terminal y devuelve la respuesta para imprimir."""
    partes = linea.strip().lower().replace(",", ".").split()
    if not partes:
        return ""
    cmd = SINONIMOS.get(partes[0], partes[0])
    if cmd == "cam":
        return ejecutar_cam(partes)
    if cmd == "alerta":
        return ejecutar_alerta(partes)
    if cmd == "salir":
        os.kill(os.getpid(), signal.SIGINT)            # como Ctrl+C: para las ruedas y cierra el programa
        return "SALIR: paro las ruedas y cierro el programa"
    if cmd not in ("seguir", "observar", "stop", "dist", "lidar"):
        return AYUDA
    dist = None
    if len(partes) > 1 and cmd in ("seguir", "dist", "lidar"):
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
        with candado:
            nadie = seguimiento["error_deg"] is None
        return (f"SEGUIR: me acerco hasta {d:.2f} m"
                + ("  (ahora no veo a nadie: sigo a la primera persona que aparezca)" if nadie else ""))
    if cmd == "lidar":
        lidar_solo.pedir()
        return (f"LIDAR: sigo solo con la lidar lo mas cercano delante (entre {LIDAR_SOLO_DIST_M[0]} y "
                f"{LIDAR_SOLO_DIST_M[1]} m, +-{LIDAR_SOLO_ANG_DEG:.0f} deg) hasta {d:.2f} m. Ponte delante")
    return {"observar": "OBSERVAR: giro y muevo la cabeza para no perderla; no avanzo",
            "stop": "STOP: motores desactivados (ruedas sin par, cabeza quieta). Camara, lidar y aviso de caida siguen"}[cmd]


def leer_terminal():
    print(AYUDA)
    for linea in sys.stdin:
        respuesta = ejecutar(linea)
        if respuesta:
            print(respuesta)


# =========================================================================== camara y seguimiento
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


def controlar(ruedas, camara):
    """Bucle del seguimiento. Si algo falla: para las ruedas, lo imprime y vuelve a empezar en 1 s."""
    while True:
        try:
            _controlar(ruedas, camara)
        except Exception:
            traceback.print_exc()
            ruedas.desactivar()
            with candado:
                seguimiento.update(modo="ERROR", texto="ERROR en el control: ruedas paradas (mira la terminal)")
            print("ERROR en el control: ruedas paradas. Vuelvo a empezar en 1 s")
            time.sleep(1)


def _controlar(ruedas, camara):
    """Con cada deteccion nueva de camara_lidar calcula el giro, el avance y la inclinacion de la camara;
    aplica las ordenes al momento (como camara_lidar_call.py) y actualiza el estado para la app."""
    global caja
    ultima_lista = None     # camara_lidar crea una lista nueva en cada deteccion: asi se nota que hay datos
    ultima_vista = 0.0      # ultima vez que vio a la persona
    t_lista, hz = None, 0.0
    error = dist = None     # angulo (deg) y distancia (m) de la persona seguida, suavizados
    error_v = None          # angulo vertical (deg, + = arriba) de la persona en la imagen, sin suavizar
    t_dist = 0.0
    centrado = avanzando = False
    giro = avance = 0
    caja_seguida = None
    situacion = "esperando detecciones"
    orden_previo = None
    ultima_vuelta = None
    ultimo_texto = None
    while True:
        time.sleep(0.02)
        with cl.candado:
            lista, imagen = cl.personas, cl.ultima_imagen
        with candado_ordenes:
            orden, dist_obj, cam_fija = ordenes["modo"], ordenes["dist"], ordenes["cam"]
        if orden != orden_previo:                    # stop <-> observar/seguir: par de las ruedas
            if orden == "stop":
                ruedas.desactivar()
            else:
                ruedas.activar()
            if orden != "lidar":
                lidar_solo.soltar()
            orden_previo = orden
        ahora = time.monotonic()
        nueva = lista is not ultima_lista
        if nueva:
            ultima_lista = lista
            if t_lista is not None:
                f = 1.0 / max(1e-3, ahora - t_lista)
                hz = f if hz == 0 else 0.8 * hz + 0.2 * f
            t_lista = ahora
        nueva_cam, lista_cam = nueva, lista          # lo que ve la camara (para las caidas)
        obj_lidar = None
        if orden == "lidar":                         # modo solo lidar: para seguir solo cuenta la lidar
            vuelta = cl.lidar.ultima()[0]
            nueva = vuelta is not None and vuelta is not ultima_vuelta
            if nueva:
                ultima_vuelta = vuelta
                obj_lidar = lidar_solo.paso(vuelta, ahora)
            lista = []

        obj = obj_lidar                              # la camara no la ve: posicion de la lidar
        if orden != "lidar" and nueva and not lista and USAR_SEGUIMIENTO_LIDAR and error is not None:
            with cl.candado:
                obj = cl.objetivo
            if (obj is None or obj["fuente"] != "lidar" or obj["dist"] is None
                    or abs(obj["angulo"] - error) > SALTO_MAX_DEG):
                obj = None

        if nueva_cam and not lista_cam and imagen is not None:   # caidas: la camara no ve a nadie
            with cl.candado:                             # la lidar de camara_lidar la sigue moviendose?
                sigue = cl.objetivo is not None and cl.objetivo["fuente"] == "lidar"
            caidas.observar(ahora, None, imagen.shape[1], imagen.shape[0], cl.lidar.ultima()[0], sigue)
        if orden == "lidar" and nueva_cam and lista_cam and imagen is not None:   # caidas tambien en modo lidar
            pc = elegir(lista_cam, imagen.shape[1], error, dist)
            x1, _, x2, _ = pc["caja"]
            caidas.observar(ahora, {"caja": pc["caja"], "dist": pc["dist"],
                                    "angulo": cl.angulo_de_pixel((x1 + x2) / 2, imagen.shape[1]) + cl.DESFASE_DEG},
                            imagen.shape[1], imagen.shape[0], cl.lidar.ultima()[0])

        if nueva and (lista or obj) and (imagen is not None or obj is not None):
            if lista:
                ancho = imagen.shape[1]
                p = elegir(lista, ancho, error, dist)
                a, d_nueva = angulo(p, ancho), p["dist"]
                caja_seguida = p["caja"]
                # caidas: angulo de la camara (centro del recuadro). El de la lidar no vale con la
                # persona tumbada por debajo de su plano: seria el de la pared de detras
                x1, _, x2, _ = p["caja"]
                caidas.observar(ahora, {"caja": p["caja"], "dist": p["dist"],
                                        "angulo": cl.angulo_de_pixel((x1 + x2) / 2, ancho) + cl.DESFASE_DEG},
                                ancho, imagen.shape[0], cl.lidar.ultima()[0])
            else:
                p = None
                a, d_nueva = obj["angulo"], obj["dist"]
                caja_seguida = None
            error = a if error is None else SUAVIZADO * a + (1 - SUAVIZADO) * error
            if d_nueva is not None:
                dist = d_nueva if dist is None else SUAVIZADO * d_nueva + (1 - SUAVIZADO) * dist
                t_dist = ahora
            elif ahora - t_dist > 0.5:
                dist = None                          # la lidar lleva un rato sin medirla
            ultima_vista = ahora

            centrado = abs(error) < (ZONA_ARRANQUE_DEG if centrado else ZONA_MUERTA_DEG)
            giro = 0 if centrado else max(-GIRO_MAX, min(GIRO_MAX, GANANCIA * error))
            texto_giro = "centrado" if centrado else ("gira a la izq" if error > 0 else "gira a la der")

            avance, texto_avance = 0, ""
            if orden in ("seguir", "lidar"):
                if caidas.bloquea_avance():
                    avanzando, texto_avance = False, "posible caida: no avanza"
                elif dist is None:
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
            if p is None:
                situacion = "solo lidar: " + situacion

            # Camara: una correccion por deteccion; solo con recuadro (si la sigue la lidar, se queda quieta)
            if p is not None:
                x1, y1, x2, y2 = p["caja"]
                error_v = angulo_vertical(y1 + TILT_OBJETIVO_Y * (y2 - y1), ancho, imagen.shape[0])
                if cam_fija is None and orden != "stop" and abs(error_v) > TILT_ZONA_MUERTA_DEG:
                    camara.mover(camara.angulo + TILT_GANANCIA * error_v)
            else:
                error_v = None
        elif ahora - ultima_vista > PERDIDA_S:
            error = dist = error_v = caja_seguida = None
            centrado = avanzando = False
            giro = avance = 0
            situacion = "sin persona: parado"
        # si no: la perdio un instante o aun no hay deteccion nueva -> sigue con la ultima orden

        if cam_fija is not None:
            camara.mover(cam_fija)                    # "cam 10": fija (solo escribe si cambia)
        elif orden != "stop" and TILT_VOLVER_S > 0 and ahora - ultima_vista > TILT_VOLVER_S:
            camara.mover(0.0)                         # sin persona un rato -> camara al centro

        caidas.tick(ahora)                            # posible_caida -> caida (alerta) al pasar T_CAIDA_S
        if orden not in ("seguir", "lidar") or caidas.bloquea_avance():
            avance = 0                                # "observar", "stop" y una caida cortan el avance
        if orden == "stop":
            giro = 0
        dando_pastilla = ocupado.is_set()
        if dando_pastilla:
            giro = avance = 0                         # soltando una pastilla: ruedas quietas
            situacion_texto = "soltando pastilla: ruedas quietas"
        else:
            situacion_texto = ("ve a la persona" if error is not None else "sin persona") + ", motores desactivados" if orden == "stop" else situacion
        g = -giro if INVERTIR_GIRO else giro
        v = -avance if INVERTIR_AVANCE else avance
        ruedas.mover(v - g, v + g)                    # g > 0 -> a la izquierda; v > 0 -> adelante

        # Estado para la app (mismos nombres que antes: ESPERANDO / SIGUIENDO / CERCA; PASTILLA lo pone
        # dar_pastilla)
        hay_persona = error is not None
        nuevo = "ESPERANDO" if not hay_persona else ("SIGUIENDO" if (giro or avance) else "CERCA")

        izq, der = (ruedas.ultima or (0, 0))
        cabecera = f"[{orden.upper()} a {dist_obj:.2f} m]" if orden in ("seguir", "lidar") else f"[{orden.upper()}]"
        texto = f"{cabecera} {situacion_texto}"
        texto += f"  |  error {error:+.1f} deg" if error is not None else "  |  error -"
        texto += f"  |  {dist:.2f} m" if dist is not None else "  |  sin distancia"
        texto += f"  |  ruedas izq {izq:+d} der {der:+d}"
        modo_cam = "fija" if cam_fija is not None else ("quieta" if orden == "stop" else "auto")
        if ruedas.bus and not camara.activa:
            modo_cam = "quieta"
        texto += f"  |  camara {camara.angulo:+.1f} deg ({modo_cam})"
        texto += f"  |  deteccion {hz:.1f} Hz"
        texto += "" if ruedas.bus else "  |  SIN MOTORES"
        texto += f"  |  {caidas.resumen()}"
        if (orden, situacion_texto) != ultimo_texto:
            print(texto)
            ultimo_texto = (orden, situacion_texto)
        with candado:
            caja = caja_seguida
            estado["persona"] = hay_persona
            if not ocupado.is_set():
                estado["estado"] = nuevo
            seguimiento.update(orden=orden, modo=situacion_texto,
                               error_deg=None if error is None else round(error, 1),
                               distancia_m=None if dist is None else round(dist, 2),
                               izq=izq, der=der, tilt_deg=round(camara.angulo, 1), camara=modo_cam,
                               aviso_camara=camara.aviso, deteccion_hz=round(hz, 1),
                               lidar_hz=round(cl.lidar.ultima()[1], 1), motores=ruedas.bus is not None,
                               texto=texto)


def capturar_app():
    """Lee la camara (la abre camara_lidar), se la pasa a la deteccion y prepara el JPG para la app,
    con el recuadro de la persona seguida y el estado (como antes) y, si hay, el aviso de caida."""
    global ultima_foto
    if cl.cam is None:                             # camara_lidar no encontro la camara: imagen gris
        imagen_gris()
        return
    while True:
        ok, imagen = cl.leer_camara()          # recortada al ojo y mejorada (VENTANA en camara_lidar)
        if not ok:
            time.sleep(0.1)
            continue
        with cl.candado:
            cl.ultima_imagen = imagen              # de aqui la saca cl.detectar
            obj = cl.objetivo
        with candado:
            c, texto = caja, estado["estado"]
        c_estado = caidas.datos()
        f = min(1.0, ANCHO_APP / imagen.shape[1])   # la app recibe una version reducida
        dibujo = cv2.resize(imagen, (int(imagen.shape[1] * f), int(imagen.shape[0] * f)))
        if c:
            x1, y1, x2, y2 = (int(v * f) for v in c)
            cv2.rectangle(dibujo, (x1, y1), (x2, y2), (0, 220, 0), 2)
        elif obj is not None and obj["fuente"] == "lidar":
            texto += "  (lidar)"
        cv2.putText(dibujo, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        if c_estado["estado"] == "caida" or c_estado["alerta"]:
            cv2.putText(dibujo, "FALL ALERT", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 3)
        elif c_estado["estado"] == "posible_caida":
            cv2.putText(dibujo, "FALL?", (10, 60), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 140, 255), 3)
        ok, jpg = cv2.imencode(".jpg", dibujo, [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


def imagen_gris():
    """Sin camara: la app ve una imagen gris fija."""
    global ultima_foto
    imagen = np.full((360, 640, 3), 80, np.uint8)
    cv2.putText(imagen, "sin camara", (220, 190), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
    ok, jpg = cv2.imencode(".jpg", imagen)
    with candado:
        ultima_foto = jpg.tobytes()


# =========================================================================== API para la app
class Api(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, codigo, datos, tipo="application/json"):
        cuerpo = datos if isinstance(datos, bytes) else json.dumps(datos, ensure_ascii=False).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", tipo)
        self.send_header("Content-Length", str(len(cuerpo)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")   # por si la app corre en web (Expo)
        self.end_headers()
        self.wfile.write(cuerpo)

    def leer_cuerpo(self):
        largo = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(largo) or b"{}")

    def do_GET(self):
        ruta = self.path.split("?")[0]
        if ruta == "/estado":
            with candado:
                datos = dict(estado)
                datos["seguimiento"] = dict(seguimiento)
            with candado_ordenes:
                datos["seguimiento"]["orden"] = ordenes["modo"]
                datos["seguimiento"]["dist_objetivo_m"] = ordenes["dist"]
            datos["hora"] = datetime.now().strftime("%H:%M")
            datos["proxima"] = proxima_toma()
            segundos, limite, forzado = estado_movil()
            with candado:
                fuera = movil["desde"] is not None
            datos["movil"] = {"fuera": fuera, "segundos": segundos, "limite": limite}
            if forzado and datos["estado"] != "PASTILLA":
                datos["estado"] = forzado
            datos["caida"] = caidas.datos()
            self.responder(200, datos)
        elif ruta == "/alerta":
            self.responder(200, caidas.datos())
        elif ruta == "/alerta/ok":
            print("[alerta] confirmada desde la app")
            self.responder(200, caidas.confirmar())
        elif ruta == "/tomas":
            self.responder(200, tomas)
        elif ruta == "/historial":
            with candado:
                self.responder(200, list(historial))
        elif ruta == "/foto":
            with candado:
                jpg = ultima_foto
            self.responder(200, jpg or b"", "image/jpeg")
        elif ruta in ("/video", "/"):
            self.send_response(200)
            self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=foto")
            self.end_headers()
            try:
                while True:
                    with candado:
                        jpg = ultima_foto
                    if jpg:
                        self.wfile.write(b"--foto\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                         + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                    time.sleep(1 / 10)
            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.responder(404, {"error": "not found"})

    def do_POST(self):
        global tomas
        ruta = self.path.split("?")[0]
        try:
            if ruta == "/tomas":
                nuevas = validar_tomas(self.leer_cuerpo())
                with candado:
                    tomas = nuevas
                    guardar_json(ARCHIVO_TOMAS, tomas)
                print("[kaira] tomas:", ", ".join(f"{t['hora']} {t['nombre']}" for t in tomas if t["activa"]))
                self.responder(200, tomas)
            elif ruta == "/pastilla":
                pedido = self.leer_cuerpo()
                toma = next((t for t in tomas if t["id"] == pedido.get("id")), None)
                if ocupado.is_set():
                    self.responder(409, {"error": "Kaira is already giving a pill"})
                    return
                threading.Thread(target=dar_pastilla, args=(toma, "app"), daemon=True).start()
                self.responder(200, {"ok": True})
            elif ruta == "/alerta/ok":
                self.rfile.read(int(self.headers.get("Content-Length", 0) or 0))   # el cuerpo da igual
                print("[alerta] confirmada desde la app")
                self.responder(200, caidas.confirmar())
            elif ruta == "/orden":
                pedido = self.leer_cuerpo()
                orden = str(pedido.get("orden", "")).strip().lower()
                orden = SINONIMOS.get(orden, orden)
                if orden not in ("seguir", "observar", "stop", "dist", "lidar"):   # ni salir, ni cam, ni alerta
                    raise ValueError("orden: seguir, observar, lidar, stop o dist")
                if orden == "dist" and pedido.get("dist") is None:
                    raise ValueError("falta la distancia (dist) en metros")
                linea = orden if pedido.get("dist") is None else f"{orden} {float(pedido['dist'])}"
                respuesta = ejecutar(linea)
                print(f"[app] {linea} -> {respuesta}")
                if respuesta.startswith(("No entiendo", "La distancia")):
                    raise ValueError(respuesta)
                with candado:
                    seg = dict(seguimiento)
                with candado_ordenes:
                    seg["orden"], seg["dist_objetivo_m"] = ordenes["modo"], ordenes["dist"]
                self.responder(200, {"seguimiento": seg, "respuesta": respuesta})
            elif ruta == "/instagram":
                abierta = bool(self.leer_cuerpo().get("abierta"))
                with candado:
                    if abierta and movil["desde"] is None:
                        movil["desde"] = time.time()
                    elif not abierta:
                        movil["desde"] = None
                print("[movil] Instagram", "abierta" if abierta else "cerrada")
                self.responder(200, {"abierta": abierta})
            elif ruta == "/movil":
                limite = int(self.leer_cuerpo()["limite"])
                if not 10 <= limite <= 24 * 3600:
                    raise ValueError("limite entre 10 s y 24 h")
                with candado:
                    movil["limite"] = limite
                print(f"[movil] limite {limite} s")
                self.responder(200, {"limite": limite})
            else:
                self.responder(404, {"error": "not found"})
        except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
            self.responder(400, {"error": str(e) or "Invalid data"})

    def do_OPTIONS(self):
        """Preflight CORS (solo si la app corre en un navegador)."""
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def salir(*_):
    raise SystemExit(0)


if __name__ == "__main__":
    ruedas = Ruedas(PUERTO_BUS, not SIM)
    ruedas.desactivar()                           # arranca en stop: ruedas paradas y sin par
    camara_motor = Camara(ruedas)                 # la cabeza se queda donde esta hasta observar/seguir
    cola = Cola()
    signal.signal(signal.SIGTERM, salir)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, salir)       # se cae el SSH -> salir parando las ruedas
    if cl is not None:
        cl.lidar.arrancar()
        threading.Thread(target=capturar_app, daemon=True).start()
        threading.Thread(target=cl.detectar, daemon=True).start()
        threading.Thread(target=controlar, args=(ruedas, camara_motor), daemon=True).start()
    else:
        imagen_gris()
    threading.Thread(target=vigilar_reloj, daemon=True).start()
    threading.Thread(target=vigilar_movil, daemon=True).start()
    threading.Thread(target=leer_terminal, daemon=True).start()
    ip = cl.mi_ip() if cl is not None else "<IP-de-la-Pi>"
    print(f"Kaira lista{' (SIMULADO)' if SIM else ''}. App -> http://{ip}:{PUERTO}  (video: /video, "
          f"caidas: /alerta). Modo: {ORDEN_INICIAL}. Ctrl+C para parar.")
    try:
        ThreadingHTTPServer(("0.0.0.0", PUERTO), Api).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        signal.signal(signal.SIGINT, signal.SIG_IGN)   # un segundo Ctrl+C ya no corta la parada
        ruedas.apagar()
        if cl is not None:
            cl.lidar.parar()
        print("Kaira se va a dormir")
