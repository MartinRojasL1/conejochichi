"""web.py — DUEÑO: D (se hace en F3). De momento no hace nada: el conejo
funciona entero sin Wi-Fi.

Plan F3:
  1. La Pi usa el Wi-Fi de casa si está configurado (NTP pone la hora sola).
     Si no hay red, crea su propia red "Kaira" (punto de acceso con NetworkManager).
  2. Un servidor web pequeño en un hilo (puerto 80 u 8080):
       GET  /           página con estado, horarios y botones
       POST /pastilla   -> kaira.pedir_pastilla()
       POST /bailar     -> kaira.pedir_baile()
       POST /horario    -> kaira.set_horario(...) y guardarlo en un archivo
       POST /hora       -> la página envía la hora del móvil (kaira.fijar_hora)
  3. actualizar() no hace nada pesado: el servidor vive en su propio hilo.
"""


def iniciar():
    pass


def actualizar():
    pass
