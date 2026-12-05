"""motores.py — DUEÑO: B (Electrónica y motores).

CONTRATO: los nombres y parámetros de las funciones públicas no se cambian
sin hablarlo en el check-in. Lo de dentro es de B.

Ahora es una versión SIMULADA que solo imprime. B la sustituye por la real:
  - Ruedas: 2x STS3215 por el driver Waveshare (USB, PUERTO_SERVOS),
    en modo rueda (velocidad continua). Librería Feetech para Python.
  - Cola y pipí: 2 servos pequeños en PIN_SERVO_COLA / PIN_SERVO_PIPI.
"""
import time

import config

_ult_l = 0
_ult_r = 0
_ultimo_drive = 0.0
_ult_cola = None


def iniciar():
    # TODO(B): abrir PUERTO_SERVOS a SERVO_BAUD y poner las ruedas en modo rueda.
    # TODO(B): preparar los servos pequeños de cola y pipí (PWM por hardware).
    print("[motores] SIMULADO: solo imprime, no mueve nada")


def actualizar():
    """Llamar en cada vuelta del bucle: parada de seguridad."""
    global _ult_l, _ult_r
    if (_ult_l or _ult_r) and time.monotonic() - _ultimo_drive > config.DRIVE_TIMEOUT:
        _ult_l = _ult_r = 0
        print("[motores] parada de seguridad (no llega drive)")


def drive(left, right):
    """Velocidad de rueda izquierda/derecha, de -1000 a 1000.
    Hay que llamarla de forma continua: si pasan DRIVE_TIMEOUT s sin llamarla, las ruedas paran."""
    global _ult_l, _ult_r, _ultimo_drive
    left = max(-1000, min(1000, int(left)))
    right = max(-1000, min(1000, int(right)))
    _ultimo_drive = time.monotonic()
    if (left, right) != (_ult_l, _ult_r):        # imprimir solo cambios
        print(f"[motores] drive {left} {right}")
        _ult_l, _ult_r = left, right


def stop_all():
    """Para las ruedas al instante."""
    global _ult_l, _ult_r
    if _ult_l or _ult_r:
        print("[motores] stop")
    _ult_l = _ult_r = 0


def tail(grados):
    """Cola: 0 abajo, 90 arriba. Arriba del todo abre el compartimento de la pastilla."""
    global _ult_cola
    grados = max(0, min(90, int(grados)))
    if grados != _ult_cola:
        print(f"[motores] cola {grados}")
        _ult_cola = grados


def dispense_pill():
    """Levanta la cola (se abre el compartimento y cae 1 pastilla) y la baja. Bloquea ~1 s."""
    stop_all()
    tail(90)
    time.sleep(0.4)
    print("[motores] *cae una pastilla*")
    time.sleep(0.4)
    tail(0)
    return True


def pee(segundos):
    """Empuja la jeringa durante `segundos`. Bloquea."""
    stop_all()
    print(f"[motores] *pipí durante {segundos} s*")
    time.sleep(segundos)


def wiggle(n):
    """Mueve la cola n veces. Bloquea."""
    for _ in range(n):
        tail(70)
        time.sleep(0.15)
        tail(10)
        time.sleep(0.15)
