"""camara_lidar.py — la camara detecta a la persona y la lidar mide a que distancia esta.

Uso en la Pi (RPLIDAR C1 conectada por su adaptador USB):
  python3 camara_lidar.py                   lidar en /dev/ttyUSB0
  python3 camara_lidar.py /dev/ttyUSB1      otro puerto (mira con: ls /dev/ttyUSB*)
  - Navegador: http://<IP-de-la-Pi>:8000  -> camara con la persona + la lidar vista desde arriba
  - http://<IP-de-la-Pi>:8000/persona     -> {"persona", "confianza", "angulo_deg", "distancia_m", "altura",
                                              "puntos", "fuente", "lidar_hz"}
  - "altura" = fraccion del alto de la imagen que ocupa la persona: sirve para ajustar ALTURA_OBJETIVO
    (no mueve las ruedas, asi que se puede usar con el conejo en el suelo sin riesgo)
  - "fuente" = "camara" (la camara la ve ahora) o "lidar" (la camara la perdio y la sigue solo la lidar)

Como junta los dos sensores:
  - La camara (MobileNet-SSD) dice SI hay persona y EN QUE DIRECCION (centro del recuadro -> angulo).
  - La lidar mide la DISTANCIA en esa direccion: los puntos que caen dentro del ancho del recuadro.
  - Si la camara la pierde (de cerca solo ve las piernas y parpadea), la lidar la sigue buscando
    cerca de su ultima posicion durante MANTENER_S segundos. confianza y altura son las ultimas
    que vio la camara. Si en ese tiempo la camara no la vuelve a ver -> persona = false.

Angulos (los del contrato): 0 = delante = hacia donde mira la camara, positivo = izquierda (como omega).
La lidar mide en sentido horario desde su triangulo, asi que angulo = -theta + LIDAR_GIRO_DEG: el giro
pasa la lidar a los ejes de la camara aunque este montada girada (todos los scripts usan ya ese angulo).

Calibrar (cada vez que se mueva la camara o la lidar):
  1. Medir con una regla CAM_X_M y CAM_Y_M: donde esta la camara respecto al centro de la lidar,
     en los ejes de la camara (X = hacia donde mira, Y = a su izquierda). Corrige el paralaje.
  2. python3 camara_lidar.py y abrir la web. Poner una botella a ~1,5 m justo sobre la linea amarilla
     vertical del video (el centro optico), sin nada mas cerca delante. La vista de la lidar marca la
     botella con un circulo amarillo y escribe "LIDAR_GIRO_DEG sugerido". Ponerlo abajo y repetir a
     1 m y a 2,5 m: tiene que salir lo mismo (+-1 deg) y "desde la camara" ~0.
  F_REL, CX_REL (lente) no cambian si no se cambia la camara ni su resolucion.

Sin lidar conectada funciona igual, solo con la camara (la distancia sale como null).
Sin camara avisa y sigue (imagen gris): solo funciona la lidar.
Necesita en la misma carpeta: MobileNetSSD_deploy.prototxt y MobileNetSSD_deploy.caffemodel
"""
import json
import math
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2
import numpy as np

# ---- Ajustes ------------------------------------------------------------------------------
PUERTO = 8000
PUERTO_LIDAR = sys.argv[1] if len(sys.argv) > 1 else "/dev/ttyUSB0"
ANCHO, ALTO = 1920, 1080    # modo de la camara: el UNICO con el sensor entero (~110 deg). 1280x720 recorta
                            #   ~15 % y descentrado; 640x480 recorta todavia mas
FPS = 15                    # 15 en vez de 30: la mitad de CPU para descomprimir 1920x1080
ANCHO_WEB = 1280            # ancho de la imagen que se manda al navegador (640 = menos Wi-Fi y CPU)
# Lente (medida 5/12 a 1920x1080 con dos botellas y un palo a angulos conocidos; modelo pinhole):
F_REL = 0.348               # focal / ancho de la imagen (668 px a 1920)
CX_REL = 0.512              # centro optico / ancho (la lente esta ~22 px a la derecha del centro)
LIDAR_GIRO_DEG = -45.0      # hacia donde apunta el triangulo de la lidar respecto a la camara (+ = a su
                            #   izquierda, - = a su derecha). 6/12 9:00: girada 45 deg a la DERECHA (antes
                            #   estaba a la izquierda: +45). Afinar con la botella
DESFASE_DEG = 0.0           # 0: el 0 de los angulos es la camara (LIDAR_GIRO_DEG ya gira la lidar a sus ejes)
CAM_X_M = 0.055             # camara por delante del centro de la lidar (m, hacia donde mira). 6/12, calibre
CAM_Y_M = 0.032             # camara a la izquierda del centro de la lidar (m, + = izquierda). 6/12: ojo
                            #   izquierdo del conejo, 31,6 mm del centro de la cara (calibre)
# Ventana del ojo (6/12): la camara va detras del agujero del ojo y ve la carcasa roja alrededor.
VENTANA = "auto"            # "auto": al arrancar busca el circulo claro del ojo y usa solo eso.
                            #   None: imagen entera (con la camara pegada al agujero ya no hace falta).
                            #   Fija: (cx, cy, r) en fraccion del ancho, alto y alto (la imprime "auto")
VENTANA_MARGEN = 0.80       # usa el 80 % del radio: el borde del agujero sale borroso y con brillo rosa
MEJORAR_IMAGEN = True       # dentro de la ventana: balance de blancos (quita el rojo) + contraste local
EXPOSICION = None           # None = automatica. Si el centro sale quemado (blanco): un numero, p. ej. 150
                            #   (rango segun la camara: v4l2-ctl -d /dev/video0 --list-ctrls)
# Para cambiarlo sin tocar el codigo (lo usa pi/arrancar_kaira.sh): KAIRA_VENTANA=off|auto,
# KAIRA_EXPOSICION=<numero>|auto
if os.environ.get("KAIRA_VENTANA", "").lower() in ("off", "no", "none", "0"):
    VENTANA = None
elif os.environ.get("KAIRA_VENTANA", "").lower() == "auto":
    VENTANA = "auto"
if os.environ.get("KAIRA_EXPOSICION", "").lower() not in ("", "auto"):
    EXPOSICION = float(os.environ["KAIRA_EXPOSICION"])
CONFIANZA_MIN = 0.5         # 0..1: por debajo no cuenta como persona
PERIODO_DETECCION = 0.3     # segundos entre analisis (~3 por segundo)
CLASE_PERSONA = 15          # en MobileNet-SSD, la clase 15 es "person"
FRACCION_CENTRAL = 0.6      # solo el 60 % central del recuadro para medir (evita el fondo)
DIST_MIN_M, DIST_MAX_M = 0.15, 6.0
MANTENER_S = 3.0            # si la camara pierde a la persona, la sigue solo con la lidar hasta 3 s
RADIO_SEGUIR_M = 0.5        # la busca en la lidar a menos de 0,5 m de donde estaba (~1,5 m/s entre analisis)
PUNTOS_MIN_SEGUIR = 3       # minimo de puntos de la lidar para darla por encontrada
VUELTAS_ARRANQUE = 15       # vueltas que se descartan mientras el motor de la lidar se estabiliza
ALCANCE_VISTA_M = 4.0       # radio de la vista de la lidar en el navegador
CALIB_SECTOR_DEG = 75       # la vista muestra el objeto mas cercano dentro de +-75 deg (para calibrar)
CALIB_DIST_MIN_M = 0.3      # ignora lo que este mas cerca (piezas del propio robot, la mesa)
TAM_VISTA = 640             # tamano en px de la vista de la lidar

carpeta = os.path.dirname(os.path.abspath(__file__))
red = cv2.dnn.readNetFromCaffe(os.path.join(carpeta, "MobileNetSSD_deploy.prototxt"),
                               os.path.join(carpeta, "MobileNetSSD_deploy.caffemodel"))


# ---- Lidar ---------------------------------------------------------------------------------
class Lidar:
    """Lee la RPLIDAR C1 en segundo plano y guarda la ultima vuelta completa."""

    def __init__(self, puerto):
        self.puerto = puerto
        self.ser = None
        self.candado = threading.Lock()
        self.vuelta = None      # np.array (N, 2): [angulo_deg (contrato), distancia_m]
        self.hz = 0.0

    def arrancar(self):
        try:
            import serial
            self.ser = serial.Serial(self.puerto, 460800, timeout=0.1)
        except Exception as e:
            print(f"[lidar] no disponible en {self.puerto} ({e}). Sigo solo con la camara.")
            self.ser = None
            return
        threading.Thread(target=self._leer, daemon=True).start()

    def parar(self):
        if self.ser:
            try:
                self.ser.write(b"\xA5\x25")     # STOP: el motor se detiene
                time.sleep(0.01)
                self.ser.close()
            except Exception:
                pass

    def ultima(self):
        with self.candado:
            return self.vuelta, self.hz

    def _cabecera(self):
        """Busca la respuesta A5 5A del SCAN y comprueba que es la de muestras de 5 bytes."""
        previo, t0 = None, time.time()
        while time.time() - t0 < 3:
            b = self.ser.read(1)
            if not b:
                continue
            if previo == 0xA5 and b[0] == 0x5A:
                resto = self.ser.read(5)
                return len(resto) == 5 and (int.from_bytes(resto[:4], "little") & 0x3FFFFFFF) == 5 and resto[4] == 0x81
            previo = b[0]
        return False

    def _leer(self):
        ser = self.ser
        ser.write(b"\xA5\x25")                 # por si seguia escaneando
        time.sleep(0.05)
        ser.reset_input_buffer()
        ser.write(b"\xA5\x20")                 # SCAN
        if not self._cabecera():
            print("[lidar] no responde al SCAN. Revisa el cable y el puerto.")
            return
        print(f"[lidar] escaneando en {self.puerto}")
        buf = bytearray()
        angs, dists = [], []
        vueltas = 0
        t_ultima = None
        while True:
            buf += ser.read(ser.in_waiting or 1)
            i = 0
            while len(buf) - i >= 5:
                b0, b1, b2, b3, b4 = buf[i:i + 5]
                if (b0 & 1) == ((b0 >> 1) & 1) or (b1 & 1) != 1:
                    i += 1                     # muestra no valida: resincroniza byte a byte
                    continue
                i += 5
                if b0 & 1:                     # bit S: empieza una vuelta nueva
                    ahora = time.monotonic()
                    vueltas += 1
                    if vueltas > VUELTAS_ARRANQUE and angs:
                        theta = np.array(angs)
                        a = (-theta + LIDAR_GIRO_DEG + 180.0) % 360.0 - 180.0   # ejes de la camara, + = izq
                        with self.candado:
                            self.vuelta = np.column_stack([a, np.array(dists)])
                            if t_ultima:
                                hz = 1.0 / max(1e-3, ahora - t_ultima)
                                self.hz = hz if self.hz == 0 else 0.8 * self.hz + 0.2 * hz
                    t_ultima = ahora
                    angs, dists = [], []
                calidad = b0 >> 2
                dist_m = (b3 | (b4 << 8)) / 4000.0
                if calidad > 0 and dist_m > 0:
                    angs.append(((b1 >> 1) | (b2 << 7)) / 64.0)
                    dists.append(dist_m)
            del buf[:i]


lidar = Lidar(PUERTO_LIDAR)


# ---- Camara --------------------------------------------------------------------------------
def abrir_camara():
    for i in range(10):
        cam = cv2.VideoCapture(i, cv2.CAP_V4L2)
        if cam.isOpened() and cam.read()[0]:
            print(f"Camara encontrada en /dev/video{i}")
            return cam
        cam.release()
    print("AVISO: no encuentro la camara (comprueba el USB con: lsusb). Sigo sin camara: solo la lidar "
          "(en los scripts con motores, el modo lidar)")
    return None


cam = abrir_camara()
if cam is not None:
    # 1920x1080 MJPG: el campo de vision completo del sensor (los modos mas pequenos recortan).
    cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)
    cam.set(cv2.CAP_PROP_FPS, FPS)
    print(f"Resolucion de la camara: {int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))}")
    if EXPOSICION is not None:
        cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 1)      # 1 = manual en V4L2
        cam.set(cv2.CAP_PROP_EXPOSURE, EXPOSICION)

candado = threading.Lock()
ultima_imagen = None
ultima_foto = None          # JPG de la camara con los recuadros
ultima_vista = None         # JPG de la lidar vista desde arriba
personas = []               # lo que ve la camara: [{"caja", "conf", "angulo", "b1", "b2", "dist", "puntos", "altura"}]
objetivo = None             # la persona que se sigue: {"angulo", "dist", "conf", "altura", "puntos", "fuente", "t_camara"}


def angulo_de_pixel(u, ancho):
    """Columna de la imagen -> angulo visto DESDE LA CAMARA (grados, + = izquierda, sin desfase).
    Modelo pinhole con el centro optico desplazado (CX_REL) y focal F_REL, medidos a 1920x1080."""
    return -math.degrees(math.atan((u - CX_REL * ancho) / (F_REL * ancho)))


BORDE_IZQ_DEG = angulo_de_pixel(0.0, 1.0)     # angulos de los bordes de la imagen (sin desfase)
BORDE_DER_DEG = angulo_de_pixel(1.0, 1.0)
CY_REL = 0.5                # centro optico vertical / alto (cambia al recortar la ventana del ojo)


# ---- Ventana del ojo: recortar al circulo claro --------------------------------------------
recorte = None              # (x0, y0, lado, mascara) si se recorta; None = imagen entera
_clahe = cv2.createCLAHE(clipLimit=1.5, tileGridSize=(8, 8))


def buscar_ventana(imagen):
    """El agujero del ojo dentro de la carcasa roja -> (cx, cy, r) en pixeles, o None si no lo ve claro.
    Lo que se ve por el agujero no es rojizo; la carcasa roja y el brillo rosa que la rodea, si
    (rojo claramente por encima del verde y del azul)."""
    imagen = cv2.GaussianBlur(imagen, (0, 0), 3)
    b, g, r_ = (c.astype(np.int16) for c in cv2.split(imagen))
    rojizo = r_ - np.maximum(g, b)
    brillo = np.maximum(np.maximum(r_, g), b)
    m = ((rojizo < 20) & (brillo > 60)).astype(np.uint8) * 255
    m = cv2.morphologyEx(m, cv2.MORPH_OPEN, np.ones((9, 9), np.uint8))
    m = cv2.morphologyEx(m, cv2.MORPH_CLOSE, np.ones((25, 25), np.uint8))
    contornos, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contornos:
        return None
    c = max(contornos, key=cv2.contourArea)
    (cx, cy), r = cv2.minEnclosingCircle(c)
    alto = imagen.shape[0]
    redondez = cv2.contourArea(c) / (math.pi * r * r)
    if not 0.08 * alto < r < 0.75 * alto or redondez < 0.55:
        return None
    return cx, cy, r


def preparar_recorte(cx, cy, r, ancho, alto):
    """Recorta a un cuadrado alrededor del circulo y recalcula la lente para la imagen recortada:
    el mismo foco en pixeles, pero relativo al nuevo ancho (asi los angulos siguen siendo correctos)."""
    global recorte, F_REL, CX_REL, CY_REL, BORDE_IZQ_DEG, BORDE_DER_DEG
    r *= VENTANA_MARGEN
    lado = int(min(2 * r, ancho, alto))
    x0 = int(max(0, min(ancho - lado, round(cx - lado / 2))))
    y0 = int(max(0, min(alto - lado, round(cy - lado / 2))))
    mascara = np.zeros((lado, lado), np.uint8)
    cv2.circle(mascara, (int(cx - x0), int(cy - y0)), int(r), 255, -1)
    f_px, cx_px = F_REL * ancho, CX_REL * ancho - x0
    F_REL, CX_REL, CY_REL = f_px / lado, cx_px / lado, (alto / 2 - y0) / lado
    BORDE_IZQ_DEG, BORDE_DER_DEG = angulo_de_pixel(0.0, 1.0), angulo_de_pixel(1.0, 1.0)
    recorte = (x0, y0, lado, mascara)
    print(f"[ventana] ojo en x={cx:.0f} y={cy:.0f} r={r:.0f} px -> recorte {lado}x{lado}; campo de vision "
          f"{BORDE_IZQ_DEG - BORDE_DER_DEG:.0f} deg. Para fijarla: VENTANA = "
          f"({cx / ancho:.3f}, {cy / alto:.3f}, {r / VENTANA_MARGEN / alto:.3f})")


def mejorar(imagen, mascara):
    """Balance de blancos (gris medio dentro del circulo) + contraste local; fuera del circulo, negro."""
    medias = cv2.mean(imagen, mask=mascara)[:3]
    gris = sum(medias) / 3
    ganancia = [min(1.4, max(0.7, gris / max(m, 1))) for m in medias]   # suave: no inventar colores
    imagen = cv2.convertScaleAbs(imagen.astype(np.float32) * np.array(ganancia, np.float32))
    lab = cv2.cvtColor(imagen, cv2.COLOR_BGR2LAB)
    lab[:, :, 0] = _clahe.apply(lab[:, :, 0])
    return cv2.cvtColor(lab, cv2.COLOR_LAB2BGR)


def aplicar_ventana(imagen):
    """La imagen tal como la usan todos: recortada al ojo (si hay ventana) y mejorada."""
    if recorte is None:
        return imagen
    x0, y0, lado, mascara = recorte
    trozo = imagen[y0:y0 + lado, x0:x0 + lado]
    if MEJORAR_IMAGEN:
        trozo = mejorar(trozo, mascara)
    return cv2.bitwise_and(trozo, trozo, mask=mascara)


def iniciar_ventana(leer, intentos=12):
    """Al arrancar: busca el ojo en varias imagenes y se queda con la mediana (si lo ve en la mayoria)."""
    if VENTANA is None:
        return
    imagen = None
    if VENTANA != "auto":
        for _ in range(intentos):
            ok, imagen = leer()
            if ok:
                break
        if imagen is not None:
            alto, ancho = imagen.shape[:2]
            cx, cy, r = VENTANA
            preparar_recorte(cx * ancho, cy * alto, r * alto, ancho, alto)
        return
    vistos = []
    for i in range(intentos):
        ok, imagen = leer()
        if ok and i >= 2:                       # las primeras salen oscuras mientras ajusta la exposicion
            v = buscar_ventana(imagen)
            if v:
                vistos.append(v)
    if imagen is None or len(vistos) < (intentos - 2) // 2:
        print("[ventana] no encuentro el agujero del ojo: uso la imagen entera")
        return
    cx, cy, r = (float(np.median([v[k] for v in vistos])) for k in range(3))
    alto, ancho = imagen.shape[:2]
    preparar_recorte(cx, cy, r, ancho, alto)


def leer_camara():
    """Como cam.read(), pero recortada al ojo y mejorada. Todos los scripts leen la camara con esto."""
    if cam is None:
        return False, None
    ok, imagen = cam.read()
    if not ok:
        return False, None
    return True, aplicar_ventana(imagen)


if cam is not None:                 # sin camara no hay ojo que buscar (el modo lidar funciona igual)
    iniciar_ventana(cam.read)


def desde_camara(angulo_lidar, dist):
    """Punto de la lidar -> angulo con que lo ve la camara (grados, + = izquierda, sin desfase).
    Tiene en cuenta que la camara no esta en el centro de la lidar (paralaje)."""
    a = np.radians(angulo_lidar)
    x = dist * np.cos(a) - CAM_X_M
    y = dist * np.sin(a) - CAM_Y_M
    return np.degrees(np.arctan2(y, x)) - DESFASE_DEG


def medir(vuelta, b1, b2):
    """Puntos de la lidar dentro del sector [b1, b2] visto desde la camara.
    Devuelve (distancia_m, angulo_lidar_deg, puntos): mediana del tercio mas cercano
    (la persona, no la pared de detras). Distancia y angulo son desde el centro de la lidar."""
    if vuelta is None:
        return None, None, 0
    lo, hi = min(b1, b2), max(b1, b2)
    a, d = vuelta[:, 0], vuelta[:, 1]
    beta = desde_camara(a, d)
    idx = np.where((beta >= lo) & (beta <= hi) & (d >= DIST_MIN_M) & (d <= DIST_MAX_M))[0]
    if idx.size == 0:
        return None, None, 0
    cerca = idx[np.argsort(d[idx])][:max(1, idx.size // 3)]
    return float(np.median(d[cerca])), float(np.median(a[cerca])), int(idx.size)


def seguir_con_lidar(vuelta, angulo, dist):
    """La camara la perdio: busca en la lidar los puntos a menos de RADIO_SEGUIR_M de su ultima
    posicion. Devuelve (angulo_deg, distancia_m, puntos) o None si no hay bastantes puntos."""
    if vuelta is None:
        return None
    a, d = np.radians(vuelta[:, 0]), vuelta[:, 1]
    x, y = d * np.cos(a), d * np.sin(a)
    x0, y0 = dist * math.cos(math.radians(angulo)), dist * math.sin(math.radians(angulo))
    m = (np.hypot(x - x0, y - y0) <= RADIO_SEGUIR_M) & (d >= DIST_MIN_M) & (d <= DIST_MAX_M)
    if m.sum() < PUNTOS_MIN_SEGUIR:
        return None
    xm, ym = float(np.median(x[m])), float(np.median(y[m]))
    return math.degrees(math.atan2(ym, xm)), math.hypot(xm, ym), int(m.sum())


def objeto_delante(vuelta, ang_max_deg, dist_min_m, dist_max_m):
    """Modo solo lidar: el grupo de puntos mas cercano delante (dentro de +-ang_max_deg y entre dist_min_m y
    dist_max_m) -> (angulo_deg, distancia_m, puntos) de su centro, o None si no hay nada."""
    if vuelta is None:
        return None
    a, d = vuelta[:, 0], vuelta[:, 1]
    m = (np.abs(a) <= ang_max_deg) & (d >= dist_min_m) & (d <= dist_max_m)
    if not m.any():
        return None
    k = int(np.argmin(np.where(m, d, np.inf)))
    return seguir_con_lidar(vuelta, float(a[k]), float(d[k]))


def capturar():
    """Lee la camara y prepara el JPG con los recuadros, el angulo y la distancia."""
    global ultima_imagen, ultima_foto
    if cam is None:                                   # sin camara: imagen gris fija en la web
        gris = np.full((360, 640, 3), 60, np.uint8)
        cv2.putText(gris, "sin camara", (220, 190), cv2.FONT_HERSHEY_SIMPLEX, 1, (200, 200, 200), 2)
        with candado:
            ultima_foto = cv2.imencode(".jpg", gris)[1].tobytes()
        return
    while True:
        ok, imagen = leer_camara()
        if not ok:
            time.sleep(0.1)
            continue
        with candado:
            ultima_imagen = imagen
            vistas = list(personas)
            obj = objetivo
        f = min(1.0, ANCHO_WEB / imagen.shape[1])
        dibujo = cv2.resize(imagen, (int(imagen.shape[1] * f), int(imagen.shape[0] * f)))
        for p in vistas:
            x1, y1, x2, y2 = (int(v * f) for v in p["caja"])
            texto = f"persona {p['conf']:.0%}  {p['angulo']:+.0f} deg"
            texto += f"  {p['dist']:.2f} m" if p["dist"] is not None else "  sin lidar"
            texto += f"  altura {p['altura']:.2f}"
            cv2.rectangle(dibujo, (x1, y1), (x2, y2), (0, 220, 0), 2)
            cv2.putText(dibujo, texto, (x1, max(25, y1 - 10)), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 220, 0), 2)
        if obj is not None and obj["fuente"] == "lidar":
            cv2.putText(dibujo, f"siguiendo con lidar: {obj['angulo']:+.0f} deg  {obj['dist']:.2f} m",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)
        u0 = int(CX_REL * dibujo.shape[1])                    # centro optico: aqui va la botella al calibrar
        cv2.line(dibujo, (u0, 0), (u0, dibujo.shape[0]), (0, 220, 255), 1)
        ok, jpg = cv2.imencode(".jpg", dibujo, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


def detectar():
    """~3 veces por segundo: busca personas y mide con la lidar en su direccion.
    Si la camara la pierde, la sigue con la lidar hasta MANTENER_S segundos."""
    global personas, objetivo
    antes = None
    while True:
        with candado:
            imagen = ultima_imagen
        if imagen is None:
            time.sleep(0.1)
            continue
        alto, ancho = imagen.shape[:2]
        blob = cv2.dnn.blobFromImage(cv2.resize(imagen, (300, 300)), 0.007843, (300, 300), 127.5)
        red.setInput(blob)
        resultado = red.forward()
        vuelta, _ = lidar.ultima()
        nuevas = []
        for i in range(resultado.shape[2]):
            conf = float(resultado[0, 0, i, 2])
            if int(resultado[0, 0, i, 1]) != CLASE_PERSONA or conf < CONFIANZA_MIN:
                continue
            x1, y1, x2, y2 = (resultado[0, 0, i, 3:7] * [ancho, alto, ancho, alto]).astype(int)
            x1, y1, x2, y2 = max(0, x1), max(0, y1), min(ancho, x2), min(alto, y2)
            centro = (x1 + x2) / 2
            media = (x2 - x1) * FRACCION_CENTRAL / 2
            b1, b2 = angulo_de_pixel(centro - media, ancho), angulo_de_pixel(centro + media, ancho)
            dist, ang_lidar, puntos = medir(vuelta, b1, b2)
            # angulo para el robot (desde el centro de la lidar); sin lidar, aproximado con la camara
            angulo = ang_lidar if ang_lidar is not None else angulo_de_pixel(centro, ancho) + DESFASE_DEG
            nuevas.append({"caja": (x1, y1, x2, y2), "conf": conf, "angulo": angulo,
                           "altura": (y2 - y1) / alto,   # fraccion del alto de la imagen (ALTURA_OBJETIVO)
                           "b1": b1, "b2": b2, "dist": dist, "puntos": puntos})
        nuevas.sort(key=lambda p: p["caja"][3] - p["caja"][1], reverse=True)   # la mas grande primero
        ahora = time.monotonic()
        if nuevas:                                   # la camara la ve: manda la camara
            p = nuevas[0]
            obj = {"angulo": p["angulo"], "dist": p["dist"], "conf": p["conf"], "altura": p["altura"],
                   "puntos": p["puntos"], "fuente": "camara", "t_camara": ahora}
        elif (objetivo is not None and objetivo["dist"] is not None
              and ahora - objetivo["t_camara"] < MANTENER_S):   # la perdio hace poco: la sigue la lidar
            seguida = seguir_con_lidar(vuelta, objetivo["angulo"], objetivo["dist"])
            obj = None if seguida is None else dict(objetivo, angulo=seguida[0], dist=seguida[1],
                                                    puntos=seguida[2], fuente="lidar")
        else:
            obj = None
        with candado:
            personas = nuevas
            objetivo = obj
        estado = obj["fuente"] if obj else None
        if estado != antes:
            if obj is None:
                print("persona: NO")
            else:
                d = f"{obj['dist']:.2f} m" if obj["dist"] is not None else "sin lidar"
                quien = "camara" if estado == "camara" else "solo lidar"
                print(f"persona: SI ({quien})  {obj['angulo']:+.0f} deg  {d}")
            antes = estado
        time.sleep(PERIODO_DETECCION)


def a_pixel(angulo_deg, dist_m):
    """Vista desde arriba: delante = arriba, izquierda = izquierda."""
    escala = (TAM_VISTA / 2) / ALCANCE_VISTA_M
    a = math.radians(angulo_deg)
    return (int(TAM_VISTA / 2 - dist_m * math.sin(a) * escala),
            int(TAM_VISTA / 2 - dist_m * math.cos(a) * escala))


def a_pixel_xy(x, y):
    """Vista desde arriba en coordenadas x (delante), y (izquierda) en metros."""
    escala = (TAM_VISTA / 2) / ALCANCE_VISTA_M
    return int(TAM_VISTA / 2 - y * escala), int(TAM_VISTA / 2 - x * escala)


def rayo_camara(beta_deg):
    """Extremos de un rayo que sale de la camara con angulo beta (visto desde la camara)."""
    a = math.radians(beta_deg + DESFASE_DEG)
    return (a_pixel_xy(CAM_X_M, CAM_Y_M),
            a_pixel_xy(CAM_X_M + ALCANCE_VISTA_M * math.cos(a), CAM_Y_M + ALCANCE_VISTA_M * math.sin(a)))


def objeto_calibracion(vuelta):
    """Objeto mas cercano delante (+-CALIB_SECTOR_DEG): (angulo, distancia, angulo desde la camara,
    LIDAR_GIRO_DEG sugerido) o None. La sugerencia supone que el objeto esta sobre la linea amarilla
    (eje de la camara): desde el centro de la lidar se tendria que ver en atan2(CAM_Y, x), con
    x^2 + CAM_Y^2 = d^2. Lo que falta para llegar a ese angulo es el giro de la lidar."""
    if vuelta is None:
        return None
    a, d = vuelta[:, 0], vuelta[:, 1]
    m = (np.abs(a) <= CALIB_SECTOR_DEG) & (d >= CALIB_DIST_MIN_M) & (d <= ALCANCE_VISTA_M)
    if not m.any():
        return None
    k = int(np.argmin(np.where(m, d, np.inf)))
    ak, dk = float(a[k]), float(d[k])
    esperado = math.degrees(math.atan2(CAM_Y_M, math.sqrt(max(dk ** 2 - CAM_Y_M ** 2, 1e-6))))
    sugerido = (LIDAR_GIRO_DEG + esperado - ak + 180.0) % 360.0 - 180.0
    return ak, dk, float(desde_camara(ak, dk) + DESFASE_DEG), sugerido


def dibujar_lidar():
    """~5 veces por segundo: dibuja la ultima vuelta de la lidar, el campo de la camara y la persona."""
    global ultima_vista
    escala = (TAM_VISTA / 2) / ALCANCE_VISTA_M
    c = TAM_VISTA // 2
    while True:
        vuelta, hz = lidar.ultima()
        with candado:
            vistas = list(personas)
            obj = objetivo
        img = np.full((TAM_VISTA, TAM_VISTA, 3), 25, np.uint8)
        for r in range(1, int(ALCANCE_VISTA_M) + 1):                     # circulos cada metro
            cv2.circle(img, (c, c), int(r * escala), (60, 60, 60), 1)
            cv2.putText(img, f"{r} m", (c + 4, c - int(r * escala) + 14), cv2.FONT_HERSHEY_SIMPLEX, 0.4, (90, 90, 90), 1)
        for borde in (BORDE_IZQ_DEG, BORDE_DER_DEG):                      # campo de vision de la camara
            cv2.line(img, *rayo_camara(borde), (0, 160, 200), 1)
        if vuelta is not None:
            for a, d in vuelta:
                if d <= ALCANCE_VISTA_M:
                    cv2.circle(img, a_pixel(a, d), 2, (200, 200, 200), -1)
        for k, p in enumerate(vistas):                                    # persona: su sector en verde
            color = (0, 230, 0) if k == 0 else (0, 120, 0)
            for b in (p["b1"], p["b2"]):
                cv2.line(img, *rayo_camara(b), color, 1)
            if k > 0 and p["dist"] is not None:
                cv2.circle(img, a_pixel(p["angulo"], p["dist"]), 8, color, 2)
        if obj is not None and obj["dist"] is not None:                   # la que se sigue:
            color = (0, 230, 0) if obj["fuente"] == "camara" else (255, 0, 255)   # verde camara, magenta lidar
            cv2.circle(img, a_pixel(obj["angulo"], obj["dist"]), 8, color, 2)
            if obj["fuente"] == "lidar":
                cv2.circle(img, a_pixel(obj["angulo"], obj["dist"]),
                           int(RADIO_SEGUIR_M * escala), (120, 0, 120), 1)        # zona donde la busca
        cerca = objeto_calibracion(vuelta)                                # para calibrar LIDAR_GIRO_DEG
        if cerca:
            cv2.circle(img, a_pixel(cerca[0], cerca[1]), 10, (0, 220, 255), 2)
        cv2.circle(img, (c, c), 6, (0, 140, 255), -1)                     # el conejo
        cv2.line(img, (c, c), (c, c - 18), (0, 140, 255), 2)              # hacia delante
        estado = f"lidar {hz:.1f} Hz" if vuelta is not None else f"lidar: sin datos ({PUERTO_LIDAR})"
        cv2.putText(img, estado, (10, 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (200, 200, 200), 1)
        if cerca:
            cv2.putText(img, f"mas cercano delante: lidar {cerca[0]:+.0f} deg  {cerca[1]:.2f} m", (10, 42),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
            cv2.putText(img, f"desde la camara: {cerca[2]:+.1f} deg (centrado en la linea -> ~0)", (10, 62),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
            cv2.putText(img, f"LIDAR_GIRO_DEG sugerido: {cerca[3]:+.1f}  (ahora {LIDAR_GIRO_DEG:+.1f})", (10, 82),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 220, 255), 1)
        cv2.circle(img, a_pixel_xy(CAM_X_M, CAM_Y_M), 4, (0, 160, 200), -1)  # la camara
        ok, jpg = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_vista = jpg.tobytes()
        time.sleep(0.2)


def mi_ip():
    """IP de la Pi en la red, para imprimir la direccion correcta."""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "<IP-de-la-Pi>"
    finally:
        s.close()


PAGINA = (b"<html><body style='margin:0;background:#000;display:flex;align-items:center;"
          b"justify-content:center;gap:8px;height:100vh'>"
          b"<img src='/video' style='max-width:66%;max-height:100vh'>"
          b"<img src='/lidar' style='max-width:33%;max-height:100vh'>"
          b"</body></html>")


class Web(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def mjpeg(self, cual):
        self.send_response(200)
        self.send_header("Content-Type", "multipart/x-mixed-replace; boundary=foto")
        self.end_headers()
        try:
            while True:
                with candado:
                    jpg = ultima_foto if cual == "video" else ultima_vista
                if jpg:
                    self.wfile.write(b"--foto\r\nContent-Type: image/jpeg\r\nContent-Length: "
                                     + str(len(jpg)).encode() + b"\r\n\r\n" + jpg + b"\r\n")
                time.sleep(1 / 15 if cual == "video" else 1 / 5)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path == "/":
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(PAGINA)
        elif self.path == "/video":
            self.mjpeg("video")
        elif self.path == "/lidar":
            self.mjpeg("lidar")
        elif self.path == "/persona":
            with candado:
                p = objetivo
            _, hz = lidar.ultima()
            datos = {"persona": p is not None,
                     "confianza": round(p["conf"], 2) if p else 0.0,
                     "angulo_deg": round(p["angulo"], 1) if p else None,
                     "distancia_m": round(p["dist"], 2) if p and p["dist"] is not None else None,
                     "altura": round(p["altura"], 2) if p else None,
                     "puntos": p["puntos"] if p else 0,
                     "fuente": p["fuente"] if p else None,
                     "lidar_hz": round(hz, 1)}
            cuerpo = json.dumps(datos).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
        else:
            self.send_error(404)


if __name__ == "__main__":
    lidar.arrancar()
    threading.Thread(target=capturar, daemon=True).start()
    threading.Thread(target=detectar, daemon=True).start()
    threading.Thread(target=dibujar_lidar, daemon=True).start()
    print(f"Abre en el portatil: http://{mi_ip()}:{PUERTO}   (Ctrl+C para parar)")
    try:
        ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        lidar.parar()
        print("Lidar parada. Adios")
