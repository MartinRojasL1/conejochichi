"""seguir_persona.py — Kaira sigue a la persona con la cámara y las ruedas.

Uso en la Pi (con las ruedas STS3215 en IDs 1 y 2, en modo rueda):
  python3 seguir_persona.py
  - Navegador: http://<IP-de-la-Pi>:8000  -> vídeo con el recuadro y la orden a las ruedas
  - Ctrl+C para parar (las ruedas se paran solas)

Necesita en la misma carpeta:
  motor_test.py (de Juan Pablo), MobileNetSSD_deploy.prototxt, MobileNetSSD_deploy.caffemodel

Cómo decide:
  - Persona a un lado de la imagen     -> gira hacia ella
  - Persona pequeña en la imagen (lejos) -> avanza; grande (cerca) -> para
  - Nadie durante PERDIDA_S             -> para
  Nunca va marcha atrás.
"""
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

from motor_test import STSBus

WHEEL_LEFT, WHEEL_RIGHT = 2, 1   # en vuestro conejo la izquierda es el ID 2 (probado el 5/12)

# ---- Ajustes (cambiar aquí) ---------------------------------------------------
PUERTO = 8000
ANCHO, ALTO = 1920, 1080  # modo de la camara: el UNICO con el sensor entero (~110 deg); 1280x720 recorta
FPS = 15                  # 15 en vez de 30: la mitad de CPU para descomprimir 1920x1080
ANCHO_WEB = 1280         # ancho de la imagen que se manda al navegador (640 = menos Wi-Fi y CPU)
CONFIANZA_MIN = 0.5      # 0..1: por debajo no cuenta como persona
PERIODO = 0.2            # segundos entre decisiones (~5 por segundo)
ALTURA_OBJETIVO = 0.6    # si la persona ocupa >= 60 % del alto de la imagen, está cerca: parar
                         # REAJUSTAR: con el campo de vision completo la persona se ve mas pequena.
                         # Ponte a la distancia a la que debe parar y lee 'altura' en el video.
VEL_MAX = 2000           # velocidad máxima de avance (unidades del servo, máx. 3000)
GIRO_MAX = 1000           # velocidad máxima de giro
ZONA_MUERTA = 0.08       # si la persona está casi centrada (±8 %), no gira
PERDIDA_S = 1.0          # sin persona durante este tiempo -> parar
INVERTIR_GIRO = False    # True si al probar gira hacia el lado contrario
INVERTIR_AVANCE = False  # True si al probar va hacia atrás en vez de hacia delante
CLASE_PERSONA = 15

carpeta = os.path.dirname(os.path.abspath(__file__))
red = cv2.dnn.readNetFromCaffe(os.path.join(carpeta, "MobileNetSSD_deploy.prototxt"),
                               os.path.join(carpeta, "MobileNetSSD_deploy.caffemodel"))
bus = STSBus()


def abrir_camara():
    indices = [int(sys.argv[1])] if len(sys.argv) > 1 else range(10)
    for i in indices:
        cam = cv2.VideoCapture(i, cv2.CAP_V4L2)
        if cam.isOpened() and cam.read()[0]:
            print(f"Camara encontrada en /dev/video{i}")
            return cam
        cam.release()
    sys.exit("No encuentro la camara. Comprueba el USB con: lsusb")


cam = abrir_camara()
# 1920x1080 MJPG: el campo de vision completo del sensor (1280x720 y 640x480 recortan y descentran).
cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))
cam.set(cv2.CAP_PROP_FRAME_WIDTH, ANCHO)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, ALTO)
cam.set(cv2.CAP_PROP_FPS, FPS)
print(f"Resolucion de la camara: {int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))}")

candado = threading.Lock()
ultima_imagen = None
ultima_foto = None
caja = None              # (x1, y1, x2, y2, confianza) de la persona que sigue
orden = "parado"         # texto para el vídeo


def ruedas(izquierda, derecha):
    """Velocidad de cada rueda; la derecha va montada al revés (igual que en motor_test drive)."""
    if INVERTIR_AVANCE:
        izquierda, derecha = -izquierda, -derecha
    bus.set_speed(WHEEL_LEFT, izquierda)
    bus.set_speed(WHEEL_RIGHT, -derecha)


def parar():
    ruedas(0, 0)


def capturar():
    """Lee la cámara y prepara el JPG con el recuadro y la orden actual."""
    global ultima_imagen, ultima_foto
    while True:
        ok, imagen = cam.read()
        if not ok:
            time.sleep(0.1)
            continue
        with candado:
            ultima_imagen = imagen
            c, texto = caja, orden
        f = min(1.0, ANCHO_WEB / imagen.shape[1])   # el navegador recibe una version reducida
        dibujo = cv2.resize(imagen, (int(imagen.shape[1] * f), int(imagen.shape[0] * f)))
        if c:
            x1, y1, x2, y2, conf = c
            altura = (y2 - y1) / imagen.shape[0]        # para ajustar ALTURA_OBJETIVO
            x1, y1, x2, y2 = int(x1 * f), int(y1 * f), int(x2 * f), int(y2 * f)
            cv2.rectangle(dibujo, (x1, y1), (x2, y2), (0, 220, 0), 2)
            cv2.putText(dibujo, f"persona {conf:.0%}  altura {altura:.2f}", (x1, max(20, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 0), 2)
        cv2.putText(dibujo, texto, (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 200, 255), 2)
        ok, jpg = cv2.imencode(".jpg", dibujo, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


def buscar_persona(imagen):
    """Devuelve la persona más grande (la más cercana) o None."""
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
    """~5 veces por segundo: busca a la persona y decide la velocidad de las ruedas."""
    global caja, orden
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

        if persona:
            ultima_vista = ahora
            x1, y1, x2, y2, _ = persona
            centro = ((x1 + x2) / 2 - ancho / 2) / (ancho / 2)   # -1 izquierda .. +1 derecha
            altura = (y2 - y1) / alto                            # 0 lejos .. 1 muy cerca
            # Suavizar para que no dé tirones
            centro_suave = centro if centro_suave is None else 0.5 * centro_suave + 0.5 * centro
            altura_suave = altura if altura_suave is None else 0.5 * altura_suave + 0.5 * altura

            giro = 0 if abs(centro_suave) < ZONA_MUERTA else GIRO_MAX * centro_suave
            if INVERTIR_GIRO:
                giro = -giro
            avance = VEL_MAX * (ALTURA_OBJETIVO - altura_suave) / ALTURA_OBJETIVO
            avance = max(0, min(VEL_MAX, avance))                # nunca marcha atrás
            izquierda, derecha = avance + giro, avance - giro    # persona a la derecha -> gira a la derecha
            ruedas(izquierda, derecha)
            texto = f"avanza {avance:.0f}  gira {giro:+.0f}" if avance or giro else "cerca: quieto"
        elif ahora - ultima_vista > PERDIDA_S:
            parar()
            centro_suave = altura_suave = None
            texto = "sin persona: parado"
        else:
            texto = orden                                         # la perdió un instante: sigue igual

        with candado:
            caja = persona
            if texto != orden:
                print(texto)
            orden = texto
        time.sleep(PERIODO)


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


class Web(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/":
            html = (b"<html><body style='margin:0;background:#000'>"
                    b"<img src='/video' style='display:block;margin:auto;max-width:100%;max-height:100vh'>"
                    b"</body></html>")
            self.send_response(200)
            self.send_header("Content-Type", "text/html")
            self.end_headers()
            self.wfile.write(html)
        elif self.path == "/video":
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
                    time.sleep(1 / 15)
            except (BrokenPipeError, ConnectionResetError):
                pass
        else:
            self.send_error(404)


if __name__ == "__main__":
    for sid in (WHEEL_LEFT, WHEEL_RIGHT):
        bus.torque(sid, True)
    parar()
    threading.Thread(target=capturar, daemon=True).start()
    threading.Thread(target=seguir, daemon=True).start()
    print(f"Siguiendo personas. Video: http://{mi_ip()}:{PUERTO}   (Ctrl+C para parar)")
    try:
        ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        parar()
        print("Ruedas paradas. Adios")
