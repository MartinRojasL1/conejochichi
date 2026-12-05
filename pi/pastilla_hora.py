"""pastilla_hora.py — Kaira básico: la app pone una hora y a esa hora la cola suelta una pastilla.

Uso en la Pi:  python3 pastilla_hora.py
Escucha en el puerto 8080. La app del iPhone le manda la hora.
"""
import json
import threading
import time
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from gpiozero import AngularServo

PUERTO = 8080
PIN_COLA = 12          # GPIO 12 = pin 32
COLA_ABAJO = 0
COLA_ARRIBA = 90
TIEMPO_ARRIBA = 0.6

servo = AngularServo(PIN_COLA, min_angle=0, max_angle=180,
                     min_pulse_width=0.0005, max_pulse_width=0.0025)
hora_pastilla = None   # "HH:MM" que manda la app
ultima_vez = None      # para no soltar dos pastillas en el mismo minuto


def mover(angulo):
    servo.angle = angulo
    time.sleep(0.5)
    servo.detach()


def soltar_pastilla():
    mover(COLA_ARRIBA)
    time.sleep(TIEMPO_ARRIBA)
    mover(COLA_ABAJO)


def vigilar_reloj():
    """Cada segundo mira la hora; si coincide con la de la app, suelta la pastilla."""
    global ultima_vez
    while True:
        ahora = datetime.now()
        minuto = ahora.strftime("%Y-%m-%d %H:%M")
        if hora_pastilla == ahora.strftime("%H:%M") and ultima_vez != minuto:
            ultima_vez = minuto
            print(f"Son las {hora_pastilla}: suelto la pastilla")
            soltar_pastilla()
        time.sleep(1)


class Web(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def responder(self, codigo, datos):
        cuerpo = json.dumps(datos).encode()
        self.send_response(codigo)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(cuerpo)))
        self.end_headers()
        self.wfile.write(cuerpo)

    def do_GET(self):
        if self.path == "/hora":
            self.responder(200, {"hora": hora_pastilla,
                                 "ahora": datetime.now().strftime("%H:%M")})
        else:
            self.responder(404, {"error": "no existe"})

    def do_POST(self):
        global hora_pastilla
        if self.path != "/hora":
            self.responder(404, {"error": "no existe"})
            return
        try:
            largo = int(self.headers.get("Content-Length", 0))
            hora = json.loads(self.rfile.read(largo))["hora"]
            h, m = (int(x) for x in hora.split(":"))
            if not (0 <= h < 24 and 0 <= m < 60):
                raise ValueError
        except (ValueError, KeyError, TypeError, AttributeError, json.JSONDecodeError):
            self.responder(400, {"error": "Hora no valida. Usa HH:MM, por ejemplo 08:30"})
            return
        hora_pastilla = f"{h:02d}:{m:02d}"
        print(f"Nueva hora de pastilla: {hora_pastilla}")
        self.responder(200, {"hora": hora_pastilla})


mover(COLA_ABAJO)
threading.Thread(target=vigilar_reloj, daemon=True).start()
print(f"Esperando la hora desde la app (puerto {PUERTO}). Hora de la Pi: "
      f"{datetime.now().strftime('%H:%M')}. Ctrl+C para parar.")
ThreadingHTTPServer(("0.0.0.0", PUERTO), Web).serve_forever()
