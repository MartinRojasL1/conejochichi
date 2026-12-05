"""kaira.py — DUEÑO: D. El cerebro: la máquina de estados del conejo.

Es el ÚNICO módulo que decide cuándo moverse (el único que llama a motores.drive()).

  ESPERANDO --(hora programada)----> PASTILLA --(melodía + pastilla)--> ESPERANDO
  ESPERANDO --(móvil fuera > X)---> ENFADADO --(protesta)--> PIPI ----> ESPERANDO
  ESPERANDO --(vuelves a casa)----> BAILANDO --(6 s)-----------------> ESPERANDO
  En ESPERANDO, si hay alguien, lo sigue (seguir.follow_command -> motores.drive).
"""
import time
from enum import Enum

import config
import motores
import seguir
import sonido
from sonido import Sonido


class Estado(Enum):
    ESPERANDO = 0
    PASTILLA = 1
    ENFADADO = 2
    PIPI = 3
    BAILANDO = 4


_estado = Estado.ESPERANDO
_estado_desde = 0.0
_pausa = False
_seguir_activo = True

# Peticiones pendientes (consola o web; en casa todo es automático)
_pedir_pastilla = False
_pedir_baile = False

# Horario de pastillas
_horario = [list(h) for h in config.HORARIO_INICIAL]
_ultimo_dia_dada = [None] * len(_horario)
_desfase_hora = 0.0          # para poner la hora sin tocar el reloj de la Pi (consola / web)

# Camita del móvil
_sim_camita = None           # None = pulsador real, True = móvil en la cama, False = fuera
_movil_fuera = False
_movil_fuera_desde = 0.0
_ultimo_pipi = None

# Persona (para el baile de bienvenida)
_habia_persona = False
_persona_se_fue = None

# Sensor de la camita (gpiozero); None en modo simulado
_sensor_camita = None


# ---------------------------------------------------------------------------
def _cambiar(estado):
    global _estado, _estado_desde
    _estado = estado
    _estado_desde = time.monotonic()
    print(f"[kaira] estado -> {estado.name}")


def _iniciar_camita():
    global _sensor_camita
    if config.SIMULADO or not config.CAMITA_CONECTADA:
        return
    try:
        from gpiozero import DigitalInputDevice
        _sensor_camita = DigitalInputDevice(config.PIN_CAMITA, pull_up=config.CAMITA_ACTIVA_EN_BAJO)
    except Exception as e:
        print(f"[kaira] sin sensor de camita ({e}): usa PHONE en la consola")


def _movil_en_cama():
    if _sim_camita is not None:
        return _sim_camita
    if _sensor_camita is None:
        return True
    return _sensor_camita.is_active    # pull_up=True invierte: LOW = activo = móvil encima


def _actualizar_camita(ahora):
    global _movil_fuera, _movil_fuera_desde
    en_cama = _movil_en_cama()
    if not en_cama and not _movil_fuera:
        _movil_fuera = True
        _movil_fuera_desde = ahora
        print("[kaira] el móvil ha salido de la camita")
    elif en_cama and _movil_fuera:
        _movil_fuera = False
        print("[kaira] el móvil vuelve a la camita")
        if _estado == Estado.ESPERANDO:
            sonido.play(Sonido.FELIZ)


def _actualizar_persona(ahora):
    global _habia_persona, _persona_se_fue, _pedir_baile
    hay = seguir.person_present()
    if not hay and _habia_persona:
        _persona_se_fue = ahora
    if hay and not _habia_persona and _persona_se_fue is not None \
            and ahora - _persona_se_fue > config.AUSENCIA_PARA_BAILAR:
        print("[kaira] ¡has vuelto!")
        _pedir_baile = True
    _habia_persona = hay


def hora_local():
    """Hora local de Kaira (reloj de la Pi + ajuste de la consola o la web)."""
    return time.localtime(time.time() + _desfase_hora)


def reloj_en_hora():
    """False si la Pi arrancó sin red y no sabe la hora."""
    return hora_local().tm_year >= 2025


def _toca_pastilla():
    if not reloj_en_hora():
        return False
    t = hora_local()
    for i, (h, m, activa) in enumerate(_horario):
        if activa and t.tm_hour == h and t.tm_min == m and _ultimo_dia_dada[i] != t.tm_yday:
            _ultimo_dia_dada[i] = t.tm_yday
            return True
    return False


def _toca_pipi(ahora):
    if not _movil_fuera or ahora - _movil_fuera_desde < config.MOVIL_FUERA_LIMITE:
        return False
    return _ultimo_pipi is None or ahora - _ultimo_pipi > config.PIPI_ESPERA


def _seguir_persona():
    vel = seguir.follow_command() if _seguir_activo else None
    if vel is None or seguir.obstacle_ahead():
        motores.drive(0, 0)
    else:
        motores.drive(*vel)


def _paso_de_baile(t):
    paso = int(t / 0.5) % 4
    if paso == 0:
        motores.drive(300, -300); motores.tail(80)
    elif paso == 1:
        motores.drive(-300, 300); motores.tail(10)
    elif paso == 2:
        motores.drive(0, 0); motores.tail(80)
    else:
        motores.drive(0, 0); motores.tail(10)


# ---------------------------------------------------------------------------
def iniciar():
    _iniciar_camita()
    _cambiar(Estado.ESPERANDO)
    sonido.play(Sonido.FELIZ)


def actualizar():
    """Llamar en cada vuelta del bucle."""
    global _pedir_pastilla, _pedir_baile, _ultimo_pipi
    if _pausa:
        return
    ahora = time.monotonic()
    _actualizar_camita(ahora)
    _actualizar_persona(ahora)
    t = ahora - _estado_desde

    if _estado == Estado.ESPERANDO:
        if _pedir_pastilla or _toca_pastilla():
            _pedir_pastilla = False
            motores.stop_all()
            sonido.play(Sonido.PASTILLA)
            _cambiar(Estado.PASTILLA)
        elif _toca_pipi(ahora):
            motores.stop_all()
            sonido.play(Sonido.ENFADO)
            _cambiar(Estado.ENFADADO)
        elif _pedir_baile:
            _pedir_baile = False
            sonido.play(Sonido.BAILE)
            _cambiar(Estado.BAILANDO)
        else:
            _seguir_persona()

    elif _estado == Estado.PASTILLA:            # primero la melodía, luego la pastilla
        if not sonido.ocupado():
            motores.dispense_pill()
            sonido.play(Sonido.FELIZ)
            _cambiar(Estado.ESPERANDO)

    elif _estado == Estado.ENFADADO:            # protesta moviendo la cola
        motores.tail(70 if int(t / 0.2) % 2 else 20)
        if t > config.ENFADO:
            motores.tail(0)
            sonido.play(Sonido.PIPI)
            _cambiar(Estado.PIPI)

    elif _estado == Estado.PIPI:                # pee() bloquea: primero suena, luego se mea
        if not sonido.ocupado():
            motores.pee(config.PIPI_DURACION)
            _ultimo_pipi = time.monotonic()
            _cambiar(Estado.ESPERANDO)

    elif _estado == Estado.BAILANDO:
        _paso_de_baile(t)
        if t > config.DURACION_BAILE:
            motores.stop_all()
            motores.tail(0)
            _cambiar(Estado.ESPERANDO)


# ---- Peticiones (consola y web, para la demo) -------------------------------------------
def pedir_pastilla():
    global _pedir_pastilla
    _pedir_pastilla = True


def pedir_baile():
    global _pedir_baile
    _pedir_baile = True


def set_seguir(on):
    global _seguir_activo
    _seguir_activo = on


def set_pausa(on):
    global _pausa
    _pausa = on
    if on:
        motores.stop_all()
    print("[kaira] PAUSA (modo manual)" if on else "[kaira] comportamiento activo")


def set_horario(i, hora, minuto, activa=True):
    if 0 <= i < len(_horario):
        _horario[i] = [hora, minuto, activa]
        _ultimo_dia_dada[i] = None


def get_horario():
    return [tuple(h) for h in _horario]


def fijar_hora(hora, minuto, segundo=0):
    """Ajusta la hora de Kaira sin cambiar el reloj de la Pi (útil sin red).
    La web app la llama con la hora del móvil cada vez que se abre."""
    global _desfase_hora
    t = time.localtime(time.time())
    actual = t.tm_hour * 3600 + t.tm_min * 60 + t.tm_sec
    deseada = hora * 3600 + minuto * 60 + segundo
    desfase = deseada - actual
    # Elegir el desfase más corto (p. ej. 23:59 en la Pi y 00:01 en el móvil = +2 min, no -23 h)
    if desfase > 12 * 3600:
        desfase -= 24 * 3600
    elif desfase < -12 * 3600:
        desfase += 24 * 3600
    _desfase_hora = desfase


def fijar_hora_desde_movil(epoch_movil):
    """La web app manda la hora exacta del móvil (segundos desde 1970).
    Si la Pi ya está en hora (tiene red), la diferencia es casi 0 y no cambia nada."""
    global _desfase_hora
    _desfase_hora = epoch_movil - time.time()


def sim_camita(modo):
    """Pruebas: None = pulsador real, True = móvil en la cama, False = fuera."""
    global _sim_camita
    _sim_camita = modo


def estado():
    return _estado.name


def imprimir_estado():
    print(f"estado={_estado.name} pausa={_pausa} seguir={_seguir_activo}")
    print(f"persona={seguir.person_present()} ang={seguir.person_angle():.0f} "
          f"dist={seguir.person_distance():.2f}")
    if _movil_fuera:
        print(f"móvil fuera desde hace {time.monotonic() - _movil_fuera_desde:.0f} s")
    else:
        print("móvil en la camita")
    t = hora_local()
    print(f"hora {t.tm_hour:02d}:{t.tm_min:02d}" if reloj_en_hora() else "hora: sin poner (usa TIME)")
    for i, (h, m, activa) in enumerate(_horario):
        if activa:
            print(f"pastilla {i}: {h:02d}:{m:02d}")
