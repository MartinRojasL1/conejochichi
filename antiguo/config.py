"""config.py — pines, puertos, IDs y tiempos. Un único sitio para todos los números.

Pines PROVISIONALES (numeración BCM de la Pi): B y C los confirman en F1
y avisan en el check-in. Todos los tiempos están en SEGUNDOS.
"""

# Se pone a True con `python main.py --sim` (o solo si no hay GPIO, p. ej. en un portátil)
SIMULADO = False

# ---- Puertos USB --------------------------------------------------------
PUERTO_SERVOS = "/dev/ttyACM0"   # driver Waveshare de los STS3215 (B)
SERVO_BAUD = 1_000_000
PUERTO_LIDAR = "/dev/ttyUSB0"    # RPLIDAR C1 (C)
LIDAR_BAUD = 460_800

# ---- GPIO (numeración BCM) ------------------------------------------------
PIN_SERVO_COLA = 12      # servo pequeño: cola + dispensador (PWM por hardware) (B)
PIN_SERVO_PIPI = 13      # servo pequeño: jeringa del pipí (PWM por hardware)   (B)
PIN_BUZZER = 21          # passive buzzer del sensor kit                        (D)
PIN_CAMITA = 17          # sensor de la camita: detecta solo si el móvil está encima (D)
                         # (módulo de luz del sensor kit tapado por el móvil, o un
                         #  microinterruptor bajo la plataforma que aprieta el peso)
CAMITA_ACTIVA_EN_BAJO = True   # True si el sensor da LOW con el móvil encima

# Mientras la camita no esté montada, se considera que el móvil está dentro
# (si no, el pin al aire diría "fuera" y el conejo se mearía cada minuto).
CAMITA_CONECTADA = False

# ---- Cola + dispensador (servo pequeño tipo SG90) ---------------------------
# Ajustar con prueba_cola.py hasta que la pastilla caiga bien.
COLA_ABAJO = 0               # grados: cola en reposo, compartimento cerrado
COLA_ARRIBA = 90             # grados: cola levantada, compartimento abierto
COLA_TIEMPO_ARRIBA = 0.6     # segundos con la cola arriba para que caiga la pastilla

# ---- IDs de los servos del bus (STS3215) ----------------------------------- (B)
ID_RUEDA_IZQ = 1
ID_RUEDA_DER = 2

# ---- Movimiento --------------------------------------------------------------
VELOCIDAD_MAX = 400      # de 1000; bajo para casa (escaleras, mascotas)
DRIVE_TIMEOUT = 0.5      # sin drive() en este tiempo -> ruedas paradas

# ---- Comportamiento (D) --------------------------------------------------------
MOVIL_FUERA_LIMITE = 30          # demo: 30 s · en casa: 30 * 60
PIPI_ESPERA = 60                 # mínimo entre dos pipís
PIPI_DURACION = 1.5
AUSENCIA_PARA_BAILAR = 60        # vuelves tras 1 min fuera -> baila
DURACION_BAILE = 6
ENFADO = 2                       # protesta antes de mearse

# Horario de pastillas: (hora, minuto, activa)
HORARIO_INICIAL = [(9, 0, True), (21, 0, True), (0, 0, False), (0, 0, False)]

# ---- Web app (D) -----------------------------------------------------------------
WEB_PUERTO = 8080                  # en el iPhone: http://<nombre-de-la-pi>.local:8080
ARCHIVO_HORARIO = "horario.json"   # aquí se guarda el horario para que no se pierda al apagar

# ---- Bucle principal -----------------------------------------------------------
FRECUENCIA_LOOP = 50     # vueltas por segundo
