"""main.py — Kaira. Arranca los módulos y los llama en cada vuelta del bucle.

Uso:
  python main.py          en la Pi, con el hardware
  python main.py --sim    en cualquier ordenador, todo simulado

Regla: NADA puede bloquear el bucle (salvo pastilla/pipí, que paran el conejo).
"""
import sys
import time

import config

if "--sim" in sys.argv:
    config.SIMULADO = True

import consola  # noqa: E402  (después de fijar SIMULADO)
import kaira    # noqa: E402
import motores  # noqa: E402
import seguir   # noqa: E402
import sonido   # noqa: E402
import web      # noqa: E402


def main():
    print("=== Kaira arrancando ===" + (" (SIMULADO)" if config.SIMULADO else ""))
    motores.iniciar()
    seguir.iniciar()
    sonido.iniciar()
    web.iniciar()
    kaira.iniciar()
    consola.iniciar()

    periodo = 1 / config.FRECUENCIA_LOOP
    try:
        while not consola.salir:
            seguir.actualizar()     # C: mirar
            consola.actualizar()    # D: escuchar
            kaira.actualizar()      # D: decidir
            sonido.actualizar()     # D: sonar
            motores.actualizar()    # B: parada de seguridad
            web.actualizar()        # D: Wi-Fi
            time.sleep(periodo)
    except KeyboardInterrupt:
        pass
    motores.stop_all()
    print("=== Kaira se va a dormir ===")


if __name__ == "__main__":
    main()
