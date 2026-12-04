"""sonido.py — DUEÑO: D. Melodías con el passive buzzer, sin bloquear.

Cada melodía es una lista de notas (frecuencia Hz, duración s); 0 Hz = silencio.
En modo simulado (o sin buzzer) solo imprime qué suena.
"""
import time
from enum import Enum

import config


class Sonido(Enum):
    FELIZ = 0
    PASTILLA = 1
    ENFADO = 2
    PIPI = 3
    BAILE = 4


MELODIAS = {
    Sonido.FELIZ: [(784, .11), (988, .11), (1175, .11), (1568, .22)],
    Sonido.PASTILLA: [(1047, .15), (0, .06), (1047, .15), (0, .06), (1319, .30)],
    Sonido.ENFADO: [(220, .20), (196, .20), (175, .40)],
    Sonido.PIPI: [(1568, .08), (1397, .08), (1245, .08), (1175, .08), (1047, .08),
                  (988, .08), (880, .08), (784, .16)],
    Sonido.BAILE: [(523, .15), (659, .15), (784, .15), (659, .15), (523, .15), (659, .15),
                   (784, .15), (1047, .30), (0, .10), (784, .15), (1047, .40)],
}

_buzzer = None
_notas = None
_indice = 0
_inicio_nota = 0.0


def iniciar():
    global _buzzer
    if config.SIMULADO:
        print("[sonido] SIMULADO: solo imprime")
        return
    try:
        from gpiozero import PWMOutputDevice
        _buzzer = PWMOutputDevice(config.PIN_BUZZER, frequency=440, initial_value=0)
    except Exception as e:                       # p. ej. en un portátil
        print(f"[sonido] sin buzzer ({e}): solo imprime")


def _tocar(freq):
    if _buzzer is None:
        return
    if freq:
        _buzzer.frequency = freq
        _buzzer.value = 0.5
    else:
        _buzzer.value = 0


def _empezar_nota():
    global _notas
    if _indice >= len(_notas):                   # fin de la melodía
        _tocar(0)
        _notas = None
        return
    _tocar(_notas[_indice][0])


def play(sonido):
    """Empieza una melodía (corta la que estuviera sonando)."""
    global _notas, _indice, _inicio_nota
    print(f"[sonido] ♪ {sonido.name.lower()}")
    _notas = MELODIAS[sonido]
    _indice = 0
    _inicio_nota = time.monotonic()
    _empezar_nota()


def actualizar():
    """Llamar en cada vuelta del bucle."""
    global _indice, _inicio_nota
    if _notas is None:
        return
    if time.monotonic() - _inicio_nota >= _notas[_indice][1]:
        _indice += 1
        _inicio_nota = time.monotonic()
        _empezar_nota()


def ocupado():
    """True mientras suena algo."""
    return _notas is not None
