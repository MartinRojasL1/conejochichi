"""ia_piernas.py — DUEÑO: quien hace la IA (con C).

Recibe UNA vuelta del lidar y devuelve dónde hay personas. Es independiente
del resto: se puede desarrollar y probar con escaneos grabados, sin robot.

Entrada:  escaneo = lista de (angulo_grados, distancia_metros), una vuelta completa.
          Ángulo 0 = delante, positivo = izquierda (misma convención que seguir.py).
Salida:   lista de (angulo_grados, distancia_metros), una por persona detectada,
          ordenada de la más cercana a la más lejana. Lista vacía si no hay nadie.

Debe tardar poco (< 50 ms en la Pi 5) y funcionar sin internet.
"""


def detectar_piernas(escaneo):
    # TODO(IA): modelo que reconoce piernas en el escaneo.
    return []
