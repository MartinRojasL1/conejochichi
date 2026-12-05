import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import cv2

PUERTO = 8000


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
cam.set(cv2.CAP_PROP_FRAME_WIDTH, 640)
cam.set(cv2.CAP_PROP_FRAME_HEIGHT, 480)
ultima_foto = None
candado = threading.Lock()


def capturar():
    global ultima_foto
    while True:
        ok, imagen = cam.read()
        if not ok:
            time.sleep(0.1)
            continue
        ok, jpg = cv2.imencode(".jpg", imagen, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if ok:
            with candado:
                ultima_foto = jpg.tobytes()


class Web(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path == "/":
            html = (b"<html><body style='margin:0;background:#000'>"
                    b"<img src='/video' style='width:100%'></body></html>")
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
print(f"Abre en el portatil: http://antareshost.local:{PUERTO}   (Ctrl+C para parar)")
ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
