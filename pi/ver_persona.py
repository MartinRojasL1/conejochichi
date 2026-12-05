"""ver_persona.py — la cámara de Kaira detecta si hay una persona (MobileNet-SSD).

Uso en la Pi:  python3 ver_persona.py
  - En el navegador del portátil: http://<IP-de-la-Pi>:8000  -> vídeo con recuadros verdes
  - En la terminal: avisa cuando aparece o desaparece una persona
  - http://<IP-de-la-Pi>:8000/persona  -> {"persona": true/false, "confianza": 0.93}

Necesita en la misma carpeta los dos archivos del modelo:
  MobileNetSSD_deploy.prototxt  y  MobileNetSSD_deploy.caffemodel

Para gastar poco: analiza solo ~3 imágenes por segundo, a 300x300 píxeles.
"""
import json
import os
import socket
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

PUERTO = 8000
ANCHO, ALTO = 1920, 1080  # modo de la camara: el UNICO con el sensor entero (~110 deg); 1280x720 recorta
FPS = 15                  # 15 en vez de 30: la mitad de CPU para descomprimir 1920x1080
ANCHO_WEB = 1280         # ancho de la imagen que se manda al navegador (640 = menos Wi-Fi y CPU)
CONFIANZA_MIN = 0.5      # 0..1: por debajo de esto no cuenta como persona
PERIODO_DETECCION = 0.3  # segundos entre análisis (~3 por segundo)
CLASE_PERSONA = 15       # en MobileNet-SSD, la clase 15 es "person"

carpeta = os.path.dirname(os.path.abspath(__file__))
red = cv2.dnn.readNetFromCaffe(os.path.join(carpeta, "MobileNetSSD_deploy.prototxt"),
                               os.path.join(carpeta, "MobileNetSSD_deploy.caffemodel"))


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
ultima_imagen = None     # última imagen de la cámara (sin dibujar)
ultima_foto = None       # última imagen en JPG con los recuadros (para el navegador)
cajas = []               # [(x1, y1, x2, y2, confianza), ...] de las personas vistas
hay_persona = False
mejor_confianza = 0.0


def capturar():
    """Lee la cámara sin parar y prepara el JPG con los recuadros dibujados."""
    global ultima_imagen, ultima_foto
    while True:
        ok, imagen = cam.read()
        if not ok:
            time.sleep(0.1)
            continue
        with candado:
            ultima_imagen = imagen
            recuadros = list(cajas)
        f = min(1.0, ANCHO_WEB / imagen.shape[1])   # el navegador recibe una version reducida
        dibujo = cv2.resize(imagen, (int(imagen.shape[1] * f), int(imagen.shape[0] * f)))
        for x1, y1, x2, y2, conf in recuadros:
            x1, y1, x2, y2 = int(x1 * f), int(y1 * f), int(x2 * f), int(y2 * f)
            cv2.rectangle(dibujo, (x1, y1), (x2, y2), (0, 220, 0), 2)
            cv2.putText(dibujo, f"persona {conf:.0%}", (x1, max(20, y1 - 8)),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 220, 0), 2)
        ok, jpg = cv2.imencode(".jpg", dibujo, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


def detectar():
    """~3 veces por segundo: pasa la última imagen por la red y guarda las personas."""
    global cajas, hay_persona, mejor_confianza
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
        nuevas = []
        for i in range(resultado.shape[2]):
            conf = float(resultado[0, 0, i, 2])
            if int(resultado[0, 0, i, 1]) == CLASE_PERSONA and conf >= CONFIANZA_MIN:
                x1, y1, x2, y2 = (resultado[0, 0, i, 3:7] * [ancho, alto, ancho, alto]).astype(int)
                nuevas.append((max(0, x1), max(0, y1), min(ancho, x2), min(alto, y2), conf))
        antes = hay_persona
        with candado:
            cajas = nuevas
            hay_persona = bool(nuevas)
            mejor_confianza = max((c[4] for c in nuevas), default=0.0)
        if hay_persona != antes:
            print(f"persona: SI ({mejor_confianza:.0%})" if hay_persona else "persona: NO")
        time.sleep(PERIODO_DETECCION)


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
        elif self.path == "/persona":
            with candado:
                datos = {"persona": hay_persona, "confianza": round(mejor_confianza, 2)}
            cuerpo = json.dumps(datos).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(cuerpo)))
            self.end_headers()
            self.wfile.write(cuerpo)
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


threading.Thread(target=capturar, daemon=True).start()
threading.Thread(target=detectar, daemon=True).start()
print(f"Abre en el portatil: http://{mi_ip()}:{PUERTO}   (Ctrl+C para parar)")
ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
