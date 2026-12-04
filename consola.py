"""consola.py — DUEÑO: D. Comandos por teclado para probar cada parte por separado.

Un hilo lee las líneas que escribes; actualizar() las ejecuta dentro del bucle,
así nunca bloquea. Escribe HELP para ver la lista.
"""
import queue
import sys
import threading

import kaira
import motores
import seguir
import sonido
from sonido import Sonido

_lineas = queue.Queue()
_manual = False
_manual_drive = None          # en MANUAL se repite el último DRIVE (drive() para solo a los 0,5 s)
salir = False

AYUDA = """--- Kaira: comandos ---
MANUAL / AUTO          pausar / reanudar el comportamiento
DRIVE l r | STOP       ruedas (-1000..1000), solo en MANUAL
TAIL g | WIGGLE n      cola (0..90) / mover la cola n veces
PILL | PEE s           probar dispensador / jeringa (segundos)
PERSON ang dist        simular persona (grados, +izq; metros)
NOPERSON               simular que no hay nadie
PHONE OUT|IN|REAL      simular la camita del móvil
PILLNOW | DANCE        pedir pastilla / baile a Kaira
FOLLOW ON|OFF          activar / desactivar el seguimiento
SOUND n                0 feliz, 1 pastilla, 2 enfado, 3 pipí, 4 baile
TIME hh:mm             poner la hora de Kaira
SCHED i hh:mm | SCHED i OFF   horario de pastillas (i = 0..3)
STATE | PING | HELP | QUIT"""


def _leer_teclado():
    for linea in sys.stdin:
        _lineas.put(linea.strip().upper())
    _lineas.put("QUIT")                      # fin de la entrada


def iniciar():
    threading.Thread(target=_leer_teclado, daemon=True).start()
    print("[consola] escribe HELP")


def _hhmm(texto):
    h, m = texto.split(":")
    return int(h), int(m)


def _ejecutar(c):
    global _manual, _manual_drive, salir
    p = c.split()
    cmd = p[0]
    if cmd == "HELP":
        print(AYUDA)
    elif cmd == "PING":
        print("PONG")
    elif cmd == "STATE":
        kaira.imprimir_estado()
    elif cmd == "QUIT":
        salir = True
    elif cmd == "MANUAL":
        _manual = True
        kaira.set_pausa(True)
    elif cmd == "AUTO":
        _manual, _manual_drive = False, None
        kaira.set_pausa(False)
    elif cmd == "DRIVE" and len(p) == 3:
        if not _manual:
            print("Primero MANUAL (si no, Kaira controla las ruedas)")
            return
        _manual_drive = (int(p[1]), int(p[2]))
    elif cmd == "STOP":
        _manual_drive = None
        motores.stop_all()
    elif cmd == "TAIL" and len(p) == 2:
        motores.tail(int(p[1]))
    elif cmd == "WIGGLE" and len(p) == 2:
        motores.wiggle(int(p[1]))
    elif cmd == "PILL":
        motores.dispense_pill()
    elif cmd == "PEE" and len(p) == 2:
        motores.pee(float(p[1]))
    elif cmd == "PERSON" and len(p) == 3:
        seguir.sim_person(True, float(p[1]), float(p[2]))
    elif cmd == "NOPERSON":
        seguir.sim_person(False)
    elif c == "PHONE OUT":
        kaira.sim_camita(False)
    elif c == "PHONE IN":
        kaira.sim_camita(True)
    elif c == "PHONE REAL":
        kaira.sim_camita(None)
    elif cmd == "PILLNOW":
        kaira.pedir_pastilla()
    elif cmd == "DANCE":
        kaira.pedir_baile()
    elif c == "FOLLOW ON":
        kaira.set_seguir(True)
    elif c == "FOLLOW OFF":
        kaira.set_seguir(False)
    elif cmd == "SOUND" and len(p) == 2:
        sonido.play(Sonido(int(p[1])))
    elif cmd == "TIME" and len(p) == 2:
        kaira.fijar_hora(*_hhmm(p[1]))
    elif cmd == "SCHED" and len(p) == 3 and p[2] == "OFF":
        kaira.set_horario(int(p[1]), 0, 0, False)
    elif cmd == "SCHED" and len(p) == 3:
        kaira.set_horario(int(p[1]), *_hhmm(p[2]))
    else:
        print(f"? '{c}' — escribe HELP")
        return
    print("OK")


def actualizar():
    """Llamar en cada vuelta del bucle."""
    while not _lineas.empty():
        c = _lineas.get()
        if c:
            try:
                _ejecutar(c)
            except (ValueError, IndexError):
                print(f"? '{c}' — revisa los números (HELP)")
    if _manual and _manual_drive:
        motores.drive(*_manual_drive)
