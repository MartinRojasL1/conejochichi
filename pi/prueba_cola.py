"""prueba_cola.py — Prueba del servo de la cola (dispensador de pastillas).

Al arrancar, la cola sube a COLA_ARRIBA (90°), espera y vuelve a bajar:
eso es soltar una pastilla. Después, cada Enter suelta otra; Q para salir.

Uso:
  python prueba_cola.py          en la Pi, con el servo conectado
  python prueba_cola.py --sim    en el portátil (pip install gpiozero), sin servo

Conexión del servo pequeño (tipo SG90) a la Pi 5:
  marrón  (GND)    -> pin 6   (GND)
  rojo    (5 V)    -> pin 2   (5 V)
  naranja (señal)  -> pin 32  (GPIO 12)

Los ángulos y el tiempo se cambian en config.py (COLA_ABAJO, COLA_ARRIBA, COLA_TIEMPO_ARRIBA).
"""
import sys
import time

from gpiozero import AngularServo, Device

import config

if "--sim" in sys.argv:
    from gpiozero.pins.mock import MockFactory, MockPWMPin
    Device.pin_factory = MockFactory(pin_class=MockPWMPin)
    print("SIMULADO: no hay servo, solo se imprime")

# Un SG90 gira unos 180° con pulsos de 0,5 a 2,5 ms
servo = AngularServo(
    config.PIN_SERVO_COLA,
    min_angle=0, max_angle=180,
    min_pulse_width=0.0005, max_pulse_width=0.0025,
)


def mover(angulo):
    """Lleva la cola a `angulo` grados y deja de empujar (así el servo no tiembla)."""
    servo.angle = angulo
    print(f"cola -> {angulo}°")
    time.sleep(0.5)          # tiempo para que el servo llegue
    servo.detach()           # sin pulsos: el servo se queda quieto y no vibra


def soltar_pastilla():
    mover(config.COLA_ARRIBA)
    time.sleep(config.COLA_TIEMPO_ARRIBA)
    mover(config.COLA_ABAJO)
    print("*pastilla*")


mover(config.COLA_ABAJO)
soltar_pastilla()
try:
    while input("Enter = otra pastilla, Q = salir > ").strip().upper() != "Q":
        soltar_pastilla()
except (KeyboardInterrupt, EOFError):
    pass
servo.close()
print("adiós")
