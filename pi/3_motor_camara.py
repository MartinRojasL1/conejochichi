"""3_motor_camara.py — motor_radar_cam.py + el tercer motor: la camara sube y baja para no perder a la persona.

Igual que motor_radar_cam.py (gira hacia la persona y, con "seguir", se acerca), y ademas el STS3215 con
ID CAM_ID (modo posicion) inclina la camara para mantener a la persona centrada en vertical, como mucho
+-TILT_LIMITE_DEG desde el centro.

Uso en la Pi (en la misma carpeta: camara_lidar.py, motor_test.py y los dos MobileNetSSD_deploy.*):
  python3 3_motor_camara.py --sin-motores      calcula y muestra las ordenes, sin mover ningun motor
  python3 3_motor_camara.py                    lidar en /dev/ttyUSB0, motores por /dev/ttyAMA0
  python3 3_motor_camara.py /dev/ttyUSB1       lidar en otro puerto
  python3 3_motor_camara.py --bus /dev/ttyACM0 motores por la placa Waveshare (USB)
  python3 3_motor_camara.py --fijar-centro     guarda la posicion ACTUAL de la camara como su centro (2048)
                                               y sale. No mueve nada. Hazlo una vez, con la camara recta.
  - Navegador: http://<IP-de-la-Pi>:8000  -> camara + lidar + ordenes (arriba)
  - http://<IP-de-la-Pi>:8000/estado       -> {"orden", "modo", "error_deg", "distancia_m", "avance", "giro",
                                               "tilt_deg", "error_v_deg", ...}
  - Ctrl+C para salir. Las ruedas se paran solas, tambien si se cae el SSH.

Comandos en la terminal mientras corre (escribir y pulsar Enter):
  seguir        sigue a la ultima persona localizada y se acerca hasta DIST_OBJETIVO_M
  seguir 1.5    lo mismo, quedandose a 1.5 m
  dist 0.8      cambia la distancia sin cambiar de modo
  centrar       solo gira para mantenerla centrada (modo al arrancar)
  parar         ruedas quietas y camara quieta; el script sigue corriendo
  cam 10        camara fija a +10 deg (+ = arriba), sin seguir a la persona. Para probar el sentido
  cam auto      la camara vuelve a seguir a la persona (modo al arrancar)
  salir         para las ruedas y cierra el programa (como Ctrl+C). Para pausar sin cerrar: parar
  ayuda         lista de comandos

Camara (tercer motor):
  Error vertical = angulo entre el centro de la imagen y un punto del recuadro de la persona
  (TILT_OBJETIVO_Y: 0 = borde de arriba, 0.5 = centro). Si |error| > TILT_ZONA_MUERTA_DEG, la camara
  corrige TILT_GANANCIA * error en cada deteccion, sin pasar nunca de +-TILT_LIMITE_DEG.
  Sin persona durante TILT_VOLVER_S vuelve al centro. Con "parar" o "cam <grados>" no sigue a nadie.
  Seguridad al arrancar: si la camara esta a mas de TILT_LIMITE_DEG + TILT_MARGEN_DEG del centro
  (por ejemplo, centro sin calibrar), no la mueve y avisa. Solucion: --fijar-centro con la camara recta.
  Primera prueba: "cam 10" -> la camara tiene que mirar hacia ARRIBA. Si mira abajo: INVERTIR_TILT = True.

Como decide (angulos del contrato: 0 = delante, + = izquierda):
  Giro: si |error| > ZONA_ARRANQUE_DEG gira hacia la persona (GANANCIA * error, max. GIRO_MAX)
        hasta que |error| < ZONA_MUERTA_DEG.
  Avance (solo en "seguir"): si esta mas de DIST_TOLERANCIA_M por encima de la distancia elegida, avanza
        con GANANCIA_DIST * (distancia - objetivo) (entre VEL_MIN y VEL_MAX) hasta llegar. Nunca va marcha atras.
        Cuanto mas torcida esta la persona, mas lento (nada a mas de ANGULO_AVANCE_DEG: primero gira).
        Sin distancia de la lidar no avanza. Si la lidar ve algo en el pasillo de delante (FRENO_M), no avanza.
  Sigue a la persona mas parecida (angulo y distancia) a la de la deteccion anterior.
  Si la camara la pierde (de cerca solo ve piernas), sigue guiandose por la lidar: camara_lidar.py la
  busca cerca de su ultima posicion durante MANTENER_S segundos (USAR_SEGUIMIENTO_LIDAR). La camara
  (tercer motor) se queda quieta mientras tanto.
  Sin persona (o sin detecciones) durante PERDIDA_S -> para; cuando reaparece alguien, sigue con el.

Las calibraciones de la camara (F_REL, CX_REL, DESFASE_DEG, CAM_X_M, CAM_Y_M) se cambian en camara_lidar.py.

Primera prueba de "seguir": conejo levantado, persona centrada a ~2 m. Las dos ruedas deben girar hacia
  DELANTE y pararse al acercarte a 1 m. Si giran hacia atras: INVERTIR_AVANCE = True.
"""
import json
import math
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
USAR_SEGUIMIENTO_LIDAR = True   # si la camara la pierde, sigue con la posicion de la lidar (False = como antes)
SALTO_MAX_DEG = 25.0       # solo acepta la de la lidar si esta a menos de 25 deg de la que seguia
PERIODO_DETECCION = 0.1    # s entre detecciones (camara_lidar usa 0.3; mas rapido = control mas fino)
ANCHO_WEB = 640            # imagen al navegador mas pequena: deja CPU para la deteccion
# Camara (tercer motor: STS3215 en modo posicion que inclina la camara arriba/abajo)
CAM_ID = 3                 # ID del servo de la camara en el bus
TILT_LIMITE_DEG = 15.0     # recorrido maximo arriba y abajo desde el centro (+-15 deg)
TILT_CENTRO = 2048         # posicion del servo con la camara recta (tras --fijar-centro es 2048)
INVERTIR_TILT = False      # SIN PROBAR: True si con "cam 10" la camara mira hacia abajo
TILT_GANANCIA = 0.5        # fraccion del error vertical que corrige en cada deteccion (1 = todo de golpe)
TILT_ZONA_MUERTA_DEG = 3.0 # con la persona a menos de +-3 deg del centro vertical no se mueve (evita temblores)
TILT_OBJETIVO_Y = 0.35     # punto del recuadro que se centra: 0 = arriba (cabeza), 0.5 = centro del cuerpo
TILT_VOLVER_S = 3.0        # sin persona durante este tiempo -> vuelve al centro (0 = se queda donde esta)
TILT_VELOCIDAD = 400       # velocidad del servo al moverse (unidades del servo; menos = imagen mas estable)
TILT_ACEL = 20             # aceleracion del servo (0-254; menos = arranca y frena mas suave)
TILT_MARGEN_DEG = 10.0     # al arrancar, si esta mas lejos del centro que el limite + esto, no se mueve
PASOS_POR_GRADO = 4096 / 360.0   # STS3215: 4096 posiciones por vuelta
REG_GOAL_POS = 42          # registro de la posicion objetivo (2 bytes)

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
FIJAR_CENTRO = "--fijar-centro" in _args
if FIJAR_CENTRO:
    _args.remove("--fijar-centro")
sys.argv = sys.argv[:1] + _args[:1]

from motor_test import STSBus, REG_TORQUE   # noqa: E402

if TILT_CENTRO - TILT_LIMITE_DEG * PASOS_POR_GRADO < 0 or TILT_CENTRO + TILT_LIMITE_DEG * PASOS_POR_GRADO > 4095:
    sys.exit("TILT_CENTRO +- TILT_LIMITE_DEG se sale de 0-4095: revisa los ajustes de la camara")


def fijar_centro():
    """Guarda la posicion actual de la camara como su centro (2048). No mueve el servo."""
    bus = STSBus(PUERTO_BUS) if PUERTO_BUS else STSBus()
    try:
        antes = bus.info(CAM_ID)
        if antes[0] is None:
            sys.exit(f"La camara (ID {CAM_ID}) no responde. Revisa con: python3 motor_test.py scan")
        bus.write_eeprom(CAM_ID, REG_TORQUE, [128])   # 128 en el registro de par = "esta posicion es 2048"
        time.sleep(0.1)
        despues = bus.info(CAM_ID)
        print(f"Camara ID {CAM_ID}: posicion {antes[0]} -> {despues[0]} (tiene que salir ~2048)")
    finally:
        bus.ser.close()


if FIJAR_CENTRO:
    fijar_centro()
    sys.exit(0)

import camara_lidar as cl          # noqa: E402  (al importarlo abre la camara y carga la red)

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


# ---- Camara (tercer motor) -----------------------------------------------------------------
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
                            f"python3 3_motor_camara.py --fijar-centro")
        else:
            with ruedas.candado:
                bus.write(CAM_ID, REG_GOAL_POS, [pos & 0xFF, pos >> 8])   # al activar el par no salta
                bus.write(CAM_ID, 41, [TILT_ACEL])                          # 41 = aceleracion
                bus.write(CAM_ID, 46, [TILT_VELOCIDAD & 0xFF, TILT_VELOCIDAD >> 8])   # 46 = velocidad
                bus.torque(CAM_ID, True)
            print(f"Camara ID {CAM_ID}: posicion {pos}, la llevo al centro ({TILT_CENTRO})")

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
    return math.degrees(math.atan((alto / 2 - v) / f))


# ---- Ordenes desde la terminal -------------------------------------------------------------
AYUDA = (f"Comandos (escribe y pulsa Enter):\n"
         f"  seguir        me acerco a la ultima persona localizada hasta {DIST_OBJETIVO_M:.1f} m\n"
         f"  seguir 1.5    lo mismo, a 1.5 m\n"
         f"  dist 0.8      cambia la distancia sin cambiar de modo\n"
         f"  centrar       solo giro para mantenerla centrada\n"
         f"  parar         ruedas y camara quietas\n"
         f"  cam 10        camara fija a +10 deg (+ = arriba, max. +-{TILT_LIMITE_DEG:.0f})\n"
         f"  cam auto      la camara vuelve a seguir a la persona\n"
         f"  salir         para las ruedas y cierra el programa (como Ctrl+C)\n"
         f"  ayuda         esta lista")
SINONIMOS = {"sigue": "seguir", "exit": "salir", "quit": "salir", "follow": "seguir", "centra": "centrar", "para": "parar", "stop": "parar",
             "quieto": "parar", "distancia": "dist", "camara": "cam", "tilt": "cam"}
candado_ordenes = threading.Lock()
ordenes = {"modo": "centrar", "dist": DIST_OBJETIVO_M, "cam": None}   # cam: None = sigue a la persona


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


def ejecutar(linea):
    """Aplica un comando de la terminal y devuelve la respuesta para imprimir."""
    partes = linea.strip().lower().replace(",", ".").split()
    if not partes:
        return ""
    cmd = SINONIMOS.get(partes[0], partes[0])
    if cmd == "cam":
        return ejecutar_cam(partes)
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
    return {"centrar": "CENTRAR: solo giro, no avanzo", "parar": "PARAR: ruedas y camara quietas"}[cmd]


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
          "tilt_deg": 0.0, "error_v_deg": None, "camara": "auto", "motores": not SIN_MOTORES,
          "texto": "arrancando"}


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
    """Con cada deteccion nueva de camara_lidar calcula el giro, el avance y la inclinacion de la camara;
    aplica las ordenes al momento."""
    global estado
    ultima_lista = None     # camara_lidar crea una lista nueva en cada deteccion: asi se nota que hay datos
    ultima_vista = 0.0      # ultima vez que vio a la persona
    t_lista, hz = None, 0.0
    error = dist = None     # angulo (deg) y distancia (m) de la persona seguida, suavizados
    error_v = None          # angulo vertical (deg, + = arriba) de la persona en la imagen, sin suavizar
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
                orden, dist_obj, cam_fija = ordenes["modo"], ordenes["dist"], ordenes["cam"]
            ahora = time.monotonic()
            nueva = lista is not ultima_lista
            if nueva:
                ultima_lista = lista
                if t_lista is not None:
                    f = 1.0 / max(1e-3, ahora - t_lista)
                    hz = f if hz == 0 else 0.8 * hz + 0.2 * f
                t_lista = ahora

            obj = None                                   # la camara no la ve: posicion de la lidar
            if nueva and not lista and USAR_SEGUIMIENTO_LIDAR and error is not None:
                with cl.candado:
                    obj = cl.objetivo
                if (obj is None or obj["fuente"] != "lidar" or obj["dist"] is None
                        or abs(obj["angulo"] - error) > SALTO_MAX_DEG):
                    obj = None

            if nueva and (lista or obj) and imagen is not None:
                ancho = imagen.shape[1]
                if lista:
                    p = elegir(lista, ancho, error, dist)
                    a, d_nueva = angulo(p, ancho), p["dist"]
                else:
                    p = None
                    a, d_nueva = obj["angulo"], obj["dist"]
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
                if p is None:
                    situacion = "solo lidar: " + situacion

                # Camara: una correccion por deteccion (la imagen ya incluye el movimiento anterior).
                # Sin suavizar: TILT_GANANCIA < 1 ya hace que corrija poco a poco.
                # Solo con recuadro: si la sigue la lidar, la camara se queda donde esta.
                if p is not None:
                    x1, y1, x2, y2 = p["caja"]
                    error_v = angulo_vertical(y1 + TILT_OBJETIVO_Y * (y2 - y1), ancho, imagen.shape[0])
                    if cam_fija is None and orden != "parar" and abs(error_v) > TILT_ZONA_MUERTA_DEG:
                        camara.mover(camara.angulo + TILT_GANANCIA * error_v)
                else:
                    error_v = None
            elif ahora - ultima_vista > PERDIDA_S:
                error = dist = error_v = None
                centrado = avanzando = False
                giro = avance = 0
                situacion = "sin persona: parado"
            # si no: la perdio un instante o aun no hay deteccion nueva -> sigue con la ultima orden

            if cam_fija is not None:
                camara.mover(cam_fija)                    # "cam 10": fija (solo escribe si cambia)
            elif orden != "parar" and TILT_VOLVER_S > 0 and ahora - ultima_vista > TILT_VOLVER_S:
                camara.mover(0.0)                         # sin persona un rato -> camara al centro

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
            texto += f"  |  ruedas izq {izq:+d} der {der:+d}"
            modo_cam = "fija" if cam_fija is not None else "auto"
            if ruedas.bus and not camara.activa:
                modo_cam = "quieta"
            texto += f"  |  camara {camara.angulo:+.1f} deg ({modo_cam})"
            texto += f"  |  deteccion {hz:.1f} Hz"
            texto += "" if ruedas.bus else "  |  SIN MOTORES"
            with candado_estado:
                if (orden, situacion) != (estado["orden"], estado["modo"]):
                    print(texto)
                estado = {"orden": orden, "dist_objetivo_m": dist_obj, "modo": situacion,
                          "error_deg": None if error is None else round(error, 1),
                          "distancia_m": None if dist is None else round(dist, 2),
                          "giro": int(giro), "avance": int(avance), "izq": izq, "der": der,
                          "deteccion_hz": round(hz, 1), "tilt_deg": round(camara.angulo, 1),
                          "error_v_deg": None if error_v is None else round(error_v, 1), "camara": modo_cam,
                          "aviso_camara": camara.aviso, "motores": ruedas.bus is not None, "texto": texto}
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
    """La web de camara_lidar (/video, /lidar, /persona) + las ordenes a ruedas y camara (/estado)."""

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
    camara = Camara(ruedas)
    camara.mover(0.0)                             # al centro, despacio (TILT_VELOCIDAD)
    signal.signal(signal.SIGTERM, salir)
    if hasattr(signal, "SIGHUP"):
        signal.signal(signal.SIGHUP, salir)       # se cae el SSH -> salir parando las ruedas
    cl.lidar.arrancar()
    for tarea in (cl.capturar, cl.detectar, cl.dibujar_lidar):
        threading.Thread(target=tarea, daemon=True).start()
    threading.Thread(target=controlar, args=(ruedas, camara), daemon=True).start()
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
