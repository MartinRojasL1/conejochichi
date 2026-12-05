"""seguir.py — DUEÑO: C (Lidar y seguimiento).

CONTRATO: los nombres de las funciones públicas no se cambian sin hablarlo.
Convención de ángulos: 0 = delante, positivo = a la IZQUIERDA del conejo, en grados.

Ahora es una versión SIMULADA: la persona se "inventa" desde la consola
(PERSON <ángulo> <distancia> / NOPERSON). C la sustituye por la real:
  1. Un hilo lee el RPLIDAR C1 (PUERTO_LIDAR) sin parar y guarda la última vuelta.
  2. actualizar() pasa esa vuelta a ia_piernas.detectar_piernas() y elige el objetivo.
  3. Las funciones de abajo devuelven el resultado. Nada aquí puede bloquear.
"""
import config

_hay = False
_angulo = 0.0
_distancia = 0.0


def iniciar():
    # TODO(C): abrir PUERTO_LIDAR a LIDAR_BAUD y arrancar un hilo que lea vueltas completas.
    print("[seguir] SIMULADO: usa PERSON / NOPERSON en la consola")


def actualizar():
    # TODO(C): tomar la última vuelta del lidar, llamar a ia_piernas.detectar_piernas(),
    #          fijar el objetivo (el mismo de la vuelta anterior) y actualizar _hay/_angulo/_distancia.
    pass


def person_present():
    """¿Hay alguien entre 0,4 y 2,5 m?"""
    return _hay


def person_angle():
    """Grados; 0 = delante, positivo = izquierda."""
    return _angulo


def person_distance():
    """Metros."""
    return _distancia


def follow_command():
    """Velocidades sugeridas (izq, der) para seguir a la persona, o None si no hay objetivo.
    Solo SUGIERE: quien llama a motores.drive() es kaira.py."""
    if not _hay:
        return None
    # Controlador proporcional sencillo (C lo afina con el robot real)
    giro = max(-config.VELOCIDAD_MAX, min(config.VELOCIDAD_MAX, _angulo * 8))
    avance = max(0, min(config.VELOCIDAD_MAX, (_distancia - 0.5) * 600))
    return int(avance - giro), int(avance + giro)   # ángulo + = izquierda -> rueda derecha más rápida


def obstacle_ahead():
    """True si hay algo a menos de 20 cm delante."""
    return _hay and _distancia < 0.2 and abs(_angulo) < 30   # TODO(C): con el lidar, cualquier objeto


def sim_person(presente, angulo=0.0, distancia=0.0):
    """Solo para pruebas sin lidar (consola: PERSON / NOPERSON)."""
    global _hay, _angulo, _distancia
    _hay, _angulo, _distancia = presente, float(angulo), float(distancia)
