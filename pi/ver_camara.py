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
ultima_foto = None
candado = threading.Lock()


def capturar():
    global ultima_foto
    while True:
        ok, imagen = cam.read()
        if not ok:
            time.sleep(0.1)
            continue
        if imagen.shape[1] > ANCHO_WEB:
            imagen = cv2.resize(imagen, (ANCHO_WEB, int(imagen.shape[0] * ANCHO_WEB / imagen.shape[1])))
        ok, jpg = cv2.imencode(".jpg", imagen, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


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


threading.Thread(target=capturar, daemon=True).start()
print(f"Abre en el portatil: http://{mi_ip()}:{PUERTO}   (Ctrl+C para parar)")
ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
