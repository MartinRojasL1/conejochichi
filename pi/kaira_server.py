"""kaira_server.py — Kaira en un solo programa (Raspberry Pi 5).

Junta lo que ya funcionaba por separado:
  - seguir a la persona con la cámara y las ruedas (seguir_persona.py)
  - soltar la pastilla con la cola a las horas programadas (pastilla_hora.py)
  - y una API para la app del iPhone (estado, tomas, historial, vídeo)

Uso:
  python3 kaira_server.py          en la Pi, con todo el hardware
  python3 kaira_server.py --sim    en cualquier ordenador: sin motores ni servo (solo imprime)

API (puerto 8080):
  GET  /estado      {"estado", "persona", "hora", "proxima": {"nombre", "dosis", "hora"} | null}
  GET  /tomas       [{"id", "nombre", "dosis", "hora": "HH:MM", "activa"}, ...]
  POST /tomas       la lista entera de tomas (la app la reemplaza al guardar)
  GET  /historial   [{"fecha": "YYYY-MM-DD", "hora": "HH:MM", "nombre", "dosis", "origen"}, ...] (nuevas primero)
  POST /pastilla    soltar una pastilla ahora  (cuerpo opcional: {"id": "<id de la toma>"})
  GET  /video       vídeo de la cámara (MJPEG) con el recuadro de la persona
  GET  /foto        la última imagen (JPG)
  POST /instagram   {"abierta": true|false}  (lo manda el Atajo del iPhone al abrir/cerrar Instagram)
  POST /movil       {"limite": <segundos>}   tiempo máximo en Instagram antes del pipí
  /estado añade "movil": {"fuera", "segundos", "limite"} y los estados "AVISO" y "PIPI"

Aviso al móvil por ntfy (opcional): KAIRA_NTFY=<canal> python3 kaira_server.py

Necesita en la misma carpeta: motor_test.py, MobileNetSSD_deploy.prototxt, MobileNetSSD_deploy.caffemodel
"""
import json
import os
import sys
import threading
import time
import uuid
import urllib.request
from datetime import datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

SIM = "--sim" in sys.argv
CARPETA = os.path.dirname(os.path.abspath(__file__))
PUERTO = 8080
ARCHIVO_TOMAS = os.path.join(CARPETA, "tomas.json")
ARCHIVO_HISTORIAL = os.path.join(CARPETA, "historial.json")

# ---- Ruedas y seguimiento (los mismos valores que en seguir_persona.py) --------------
RUEDA_IZQ, RUEDA_DER = 2, 1    # en vuestro conejo la izquierda es el ID 2 (probado el 5/12)
INVERTIR_GIRO = False          # True si gira hacia el lado contrario
INVERTIR_AVANCE = False        # True si avanza hacia atrás
CONFIANZA_MIN = 0.5
PERIODO = 0.2
ALTURA_OBJETIVO = 0.6           # REAJUSTAR con el campo de vision completo (ver seguir_persona.py)
VEL_MAX = 2000
GIRO_MAX = 1000
ZONA_MUERTA = 0.08
PERDIDA_S = 1.0
CLASE_PERSONA = 15
ANCHO, ALTO = 1920, 1080       # modo de la camara: el UNICO con el sensor entero (~110 deg); 1280x720 recorta
FPS = 15                       # 15 en vez de 30: la mitad de CPU para descomprimir 1920x1080
ANCHO_APP = 640                # ancho del video que se manda a la app (movil: menos Wi-Fi)

# ---- Cola + dispensador (los mismos valores que en pastilla_hora.py) ------------------
PIN_COLA = 12
COLA_ABAJO = 0
COLA_ARRIBA = 90
TIEMPO_ARRIBA = 0.6

candado = threading.Lock()
estado = {"estado": "ESPERANDO", "persona": False}
ultima_imagen = None
ultima_foto = None
caja = None
ocupado = threading.Event()        # activo mientras suelta una pastilla: las ruedas no se mueven

# ---- Tiempo en Instagram (Atajo del iPhone -> POST /instagram) ------------------------
NTFY_CANAL = os.environ.get("KAIRA_NTFY", "")   # vacío = sin avisos por ntfy
movil = {"desde": None, "limite": 300}          # desde = time.time() al abrir Instagram


# =========================================================================== hardware
class Hardware:
    """Ruedas (bus STS3215) y cola (servo pequeño). En --sim solo imprime."""

    def __init__(self):
        self.bus = None
        self.cola = None
        self.candado_bus = threading.Lock()
        self.ultima_orden = (0, 0)
        if SIM:
            print("[hw] SIMULADO: ni ruedas ni servo")
            return
        from gpiozero import AngularServo
        from motor_test import STSBus
        self.bus = STSBus()
        for sid in (RUEDA_IZQ, RUEDA_DER):
            self.bus.torque(sid, True)
        self.cola = AngularServo(PIN_COLA, min_angle=0, max_angle=180,
                                 min_pulse_width=0.0005, max_pulse_width=0.0025)
        self.mover_cola(COLA_ABAJO)

    def ruedas(self, izquierda, derecha):
        if INVERTIR_AVANCE:
            izquierda, derecha = -izquierda, -derecha
        orden = (int(izquierda), int(derecha))
        if self.bus is None:
            if orden != self.ultima_orden:
                print(f"[hw] ruedas izq={orden[0]} der={orden[1]}")
        else:
            with self.candado_bus:
                self.bus.set_speed(RUEDA_IZQ, orden[0])
                self.bus.set_speed(RUEDA_DER, -orden[1])   # la derecha va montada al revés
        self.ultima_orden = orden

    def parar(self):
        self.ruedas(0, 0)

    def mover_cola(self, angulo):
        if self.cola is None:
            print(f"[hw] cola {angulo}")
            time.sleep(0.5)
            return
        self.cola.angle = angulo
        time.sleep(0.5)
        self.cola.detach()

    def soltar_pastilla(self):
        self.mover_cola(COLA_ARRIBA)
        time.sleep(TIEMPO_ARRIBA)
        self.mover_cola(COLA_ABAJO)


hw = Hardware()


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
        raise ValueError("Hasta 10 tomas")
    limpias = []
    for t in lista:
        nombre = str(t.get("nombre", "")).strip()[:40]
        dosis = str(t.get("dosis", "")).strip()[:40]
        h, m = (int(x) for x in str(t.get("hora", "")).split(":"))
        if not nombre:
            raise ValueError("Cada toma necesita un nombre")
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError(f"Hora no valida en {nombre}")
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
        hw.parar()
        nombre = toma["nombre"] if toma else "Pastilla"
        print(f"[kaira] soltando: {nombre} ({origen})")
        hw.soltar_pastilla()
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
            avisar("¡Voy a hacer pipí en un momento!" if forzado == "AVISO" else "¡Kaira está haciendo pipí! Deja Instagram.")
        time.sleep(1)


# =========================================================================== cámara y seguimiento
red = None
_prototxt = os.path.join(CARPETA, "MobileNetSSD_deploy.prototxt")
_modelo = os.path.join(CARPETA, "MobileNetSSD_deploy.caffemodel")
if os.path.exists(_prototxt) and os.path.exists(_modelo):
    red = cv2.dnn.readNetFromCaffe(_prototxt, _modelo)
else:
    print("[camara] sin modelo MobileNet-SSD: no detectara personas")


def abrir_camara():
    for i in range(10):
        cam = cv2.VideoCapture(i, cv2.CAP_V4L2)
        if cam.isOpened() and cam.read()[0]:
            print(f"[camara] encontrada en /dev/video{i}")
            cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
            cam.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
            cam.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)
            cam.set(cv2.CAP_PROP_FPS, FPS)
            print(f"[camara] {int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
            return cam
        cam.release()
    print("[camara] no encontrada: la app vera una imagen gris")
    return None


def capturar(cam):
    """Lee la cámara y prepara el JPG para la app, con el recuadro y el estado."""
    global ultima_imagen, ultima_foto
    while True:
        if cam is None:
            imagen = np.full((360, 640, 3), 80, np.uint8)
            cv2.putText(imagen, "sin camara", (220, 190), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
            time.sleep(0.2)
        else:
            ok, imagen = cam.read()
            if not ok:
                time.sleep(0.1)
                continue
        with candado:
            ultima_imagen = imagen
            c, texto = caja, estado["estado"]
        f = min(1.0, ANCHO_APP / imagen.shape[1])   # la app recibe una version reducida
        dibujo = cv2.resize(imagen, (int(imagen.shape[1] * f), int(imagen.shape[0] * f)))
        if c:
            x1, y1, x2, y2, conf = c
            x1, y1, x2, y2 = int(x1 * f), int(y1 * f), int(x2 * f), int(y2 * f)
            cv2.rectangle(dibujo, (x1, y1), (x2, y2), (0, 220, 0), 2)
        cv2.putText(dibujo, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        ok, jpg = cv2.imencode(".jpg", dibujo, [cv2.IMWRITE_JPEG_QUALITY, 75])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


def buscar_persona(imagen):
    if red is None:
        return None
    alto, ancho = imagen.shape[:2]
    blob = cv2.dnn.blobFromImage(cv2.resize(imagen, (300, 300)), 0.007843, (300, 300), 127.5)
    red.setInput(blob)
    resultado = red.forward()
    mejor = None
    for i in range(resultado.shape[2]):
        conf = float(resultado[0, 0, i, 2])
        if int(resultado[0, 0, i, 1]) == CLASE_PERSONA and conf >= CONFIANZA_MIN:
            x1, y1, x2, y2 = (resultado[0, 0, i, 3:7] * [ancho, alto, ancho, alto]).astype(int)
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(ancho, x2), min(alto, y2)
            if mejor is None or (y2 - y1) > (mejor[3] - mejor[1]):
                mejor = (x1, y1, x2, y2, conf)
    return mejor


def seguir():
    """~5 veces por segundo: busca a la persona y mueve las ruedas (si no está dando una pastilla)."""
    global caja
    ultima_vista = 0.0
    centro_suave = altura_suave = None
    while True:
        with candado:
            imagen = ultima_imagen
        if imagen is None:
            time.sleep(0.1)
            continue
        alto, ancho = imagen.shape[:2]
        persona = buscar_persona(imagen)
        ahora = time.monotonic()
        nuevo = None
        if ocupado.is_set():
            pass                                              # dando pastilla: no tocar las ruedas
        elif persona:
            ultima_vista = ahora
            x1, y1, x2, y2, _ = persona
            centro = ((x1 + x2) / 2 - ancho / 2) / (ancho / 2)
            altura = (y2 - y1) / alto
            centro_suave = centro if centro_suave is None else 0.5 * centro_suave + 0.5 * centro
            altura_suave = altura if altura_suave is None else 0.5 * altura_suave + 0.5 * altura
            giro = 0 if abs(centro_suave) < ZONA_MUERTA else GIRO_MAX * centro_suave
            if INVERTIR_GIRO:
                giro = -giro
            avance = max(0, min(VEL_MAX, VEL_MAX * (ALTURA_OBJETIVO - altura_suave) / ALTURA_OBJETIVO))
            hw.ruedas(avance + giro, avance - giro)
            nuevo = "SIGUIENDO" if (avance or giro) else "CERCA"
        elif ahora - ultima_vista > PERDIDA_S:
            hw.parar()
            centro_suave = altura_suave = None
            nuevo = "ESPERANDO"
        with candado:
            caja = persona
            estado["persona"] = persona is not None
            if nuevo and not ocupado.is_set():
                estado["estado"] = nuevo
        time.sleep(PERIODO)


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
        self.end_headers()
        self.wfile.write(cuerpo)

    def leer_cuerpo(self):
        largo = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(largo) or b"{}")

    def do_GET(self):
        if self.path == "/estado":
            with candado:
                datos = dict(estado)
            datos["hora"] = datetime.now().strftime("%H:%M")
            datos["proxima"] = proxima_toma()
            segundos, limite, forzado = estado_movil()
            with candado:
                fuera = movil["desde"] is not None
            datos["movil"] = {"fuera": fuera, "segundos": segundos, "limite": limite}
            if forzado and datos["estado"] != "PASTILLA":
                datos["estado"] = forzado
            self.responder(200, datos)
        elif self.path == "/tomas":
            self.responder(200, tomas)
        elif self.path == "/historial":
            with candado:
                self.responder(200, list(historial))
        elif self.path == "/foto":
            with candado:
                jpg = ultima_foto
            self.responder(200, jpg or b"", "image/jpeg")
        elif self.path in ("/video", "/"):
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
            self.responder(404, {"error": "no existe"})

    def do_POST(self):
        global tomas
        try:
            if self.path == "/tomas":
                nuevas = validar_tomas(self.leer_cuerpo())
                with candado:
                    tomas = nuevas
                    guardar_json(ARCHIVO_TOMAS, tomas)
                print("[kaira] tomas:", ", ".join(f"{t['hora']} {t['nombre']}" for t in tomas if t["activa"]))
                self.responder(200, tomas)
            elif self.path == "/pastilla":
                pedido = self.leer_cuerpo()
                toma = next((t for t in tomas if t["id"] == pedido.get("id")), None)
                if ocupado.is_set():
                    self.responder(409, {"error": "Kaira ya esta dando una pastilla"})
                    return
                threading.Thread(target=dar_pastilla, args=(toma, "app"), daemon=True).start()
                self.responder(200, {"ok": True})
            elif self.path == "/instagram":
                abierta = bool(self.leer_cuerpo().get("abierta"))
                with candado:
                    if abierta and movil["desde"] is None:
                        movil["desde"] = time.time()
                    elif not abierta:
                        movil["desde"] = None
                print("[movil] Instagram", "abierta" if abierta else "cerrada")
                self.responder(200, {"abierta": abierta})
            elif self.path == "/movil":
                limite = int(self.leer_cuerpo()["limite"])
                if not 10 <= limite <= 24 * 3600:
                    raise ValueError("limite entre 10 s y 24 h")
                with candado:
                    movil["limite"] = limite
                print(f"[movil] limite {limite} s")
                self.responder(200, {"limite": limite})
            else:
                self.responder(404, {"error": "no existe"})
        except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError) as e:
            self.responder(400, {"error": str(e) or "Datos no validos"})


if __name__ == "__main__":
    camara = abrir_camara()
    threading.Thread(target=capturar, args=(camara,), daemon=True).start()
    threading.Thread(target=seguir, daemon=True).start()
    threading.Thread(target=vigilar_reloj, daemon=True).start()
    threading.Thread(target=vigilar_movil, daemon=True).start()
    print(f"Kaira lista{' (SIMULADO)' if SIM else ''}. App -> puerto {PUERTO}. Ctrl+C para parar.")
    try:
        ThreadingHTTPServer(("0.0.0.0", PUERTO), Api).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        hw.parar()
        print("Kaira se va a dormir")
