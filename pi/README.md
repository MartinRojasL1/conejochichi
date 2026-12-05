# `pi/` — código de la Raspberry Pi 5

Todo lo que corre a bordo de Kaira. Aquí está qué hace cada script, cómo se usa y qué convenciones comparten.
Está pensado para el equipo y para cualquier asistente de IA (Claude, Copilot…) que trabaje en el repo:
**léelo antes de tocar el código de `pi/`.**

## Resumen

| Script | Qué hace | Usa | Puerto | Estado (5/12) |
|---|---|---|:-:|---|
| `kaira_server.py` | **Programa principal**: seguir + pastillas + API para la app | cámara, ruedas, cola | 8080 | En pruebas |
| `motor_radar_cam.py` | Seguimiento con cámara + lidar. Arranca **solo girando**; con la orden `seguir` se acerca hasta la distancia elegida | cámara, lidar, ruedas | 8000 | Giro probado con hardware; `seguir` solo probado en simulación |
| `camara_lidar.py` | La cámara detecta a la persona y la lidar mide su distancia. Sirve para calibrar y es el módulo que importa `motor_radar_cam.py` | cámara, lidar | 8000 | Funciona; calibración pendiente |
| `seguir_persona.py` | Seguimiento solo con cámara: gira hacia la persona y avanza según lo grande que se ve | cámara, ruedas | 8000 | Funciona; reajustar `ALTURA_OBJETIVO` |
| `ver_persona.py` | Detecta personas y lo muestra en el navegador | cámara | 8000 | Funciona |
| `ver_camara.py` | Solo el vídeo de la cámara | cámara | 8000 | Funciona |
| `motor_test.py` | Test de los servos STS3215 (bus) y PWM. Define `STSBus`, que usan los demás scripts | ruedas, servos PWM | — | Funciona |
| `pastilla_hora.py` | Primera versión: suelta la pastilla a una hora | cola | 8080 | Funciona |
| `prueba_cola.py` | Mueve el servo de la cola | cola | — | Funciona |

> **Solo un script a la vez.** Comparten la cámara, la lidar, el bus de servos y el puerto 8000.
> Antes de lanzar otro: `ps aux | grep python` y, si hace falta, `pkill -f <script>.py`.

## Preparar la Pi (una sola vez)

```
sudo apt install -y python3-opencv python3-numpy python3-serial python3-gpiozero python3-lgpio git
echo "dtparam=uart0=on" | sudo tee -a /boot/firmware/config.txt   # bus de servos en GPIO14/15
# quitar "console=serial0,115200" de /boot/firmware/cmdline.txt si aparece
sudo reboot
ls -l /dev/ttyAMA0                                                 # tiene que existir
```

Los archivos del modelo de visión no están en git (pesan mucho). Descárgalos en la misma carpeta que los scripts:

```
wget https://raw.githubusercontent.com/djmv/MobilNet_SSD_opencv/master/MobileNetSSD_deploy.prototxt
wget https://github.com/djmv/MobilNet_SSD_opencv/raw/master/MobileNetSSD_deploy.caffemodel
```

## Cómo se trabaja con la Pi

- **Entrar:** `ssh antares@<IP>`. La IP sale con `hostname -I` en la Pi. En la Wi-Fi del evento `antareshost.local` no se resuelve: usa la IP.
- **Copiar código desde el portátil:** `scp pi/*.py antares@<IP>:~/<carpeta>/`, o clona el repo en la Pi.
  Los scripts que importan a otros tienen que estar en la misma carpeta: `motor_radar_cam.py` necesita `camara_lidar.py`,
  `motor_test.py` y los dos `MobileNetSSD_deploy.*`.
- **Ver el vídeo:** `http://<IP>:8000` (o `:8080` con `kaira_server.py`). Los scripts imprimen la dirección real al arrancar.
- **Copias en la Pi (5/12):** las de Martin están en `~` y las de Miguel en `~/miguel`.

## Hardware y convenciones

| | |
|---|---|
| **Cámara** | USB, `/dev/video0`. Se abre a **1280×720 MJPG** (16:9, campo de visión completo). Los modos 4:3 como 640×480 recortan el centro de la imagen |
| **Ruedas** | 2× STS3215 en modo rueda. Bus a 1 Mbaud en `/dev/ttyAMA0`: GPIO14 (pin 8, TX) con 1 kΩ y GPIO15 (pin 10, RX). **Izquierda = ID 2, derecha = ID 1.** La derecha va montada al revés, así que el código invierte su signo |
| **Placa Waveshare** | Alternativa al truco de la resistencia: por USB, con `--bus /dev/ttyACM0` |
| **Cola** | Servo PWM en GPIO12 (pin 32) |
| **Lidar** | RPLIDAR C1 con su adaptador USB, `/dev/ttyUSB0`, 460800 baudios |
| **Ángulos** | Contrato común: 0 = delante, **positivo = izquierda**, en grados. La lidar mide en sentido horario, así que ángulo = −θ |
| **Velocidades** | En unidades del servo, máximo 3000 |

## `motor_radar_cam.py`

Mantiene a la persona centrada girando en el sitio y, cuando se lo pides, se acerca hasta una distancia que eliges.
El ángulo sale de la cámara y la distancia, de la lidar.

### Uso

```
python3 motor_radar_cam.py --sin-motores       # calcula y muestra las órdenes sin mover las ruedas
python3 motor_radar_cam.py                     # lidar en /dev/ttyUSB0, ruedas por /dev/ttyAMA0
python3 motor_radar_cam.py /dev/ttyUSB1        # lidar en otro puerto
python3 motor_radar_cam.py --bus /dev/ttyACM0  # ruedas por la placa Waveshare (USB)
```

- `http://<IP>:8000`: cámara + vista de la lidar + orden a las ruedas (texto de arriba).
- `http://<IP>:8000/estado`: JSON con `orden`, `modo`, `error_deg`, `distancia_m`, `avance`, `giro`, `izq`, `der`…
- Al arrancar imprime la lista de comandos. Si no sale, la copia de la Pi es una versión antigua.

### Comandos (se escriben en la terminal SSH mientras corre, y Enter)

| Comando | Qué hace |
|---|---|
| `centrar` | Solo gira para mantener a la persona centrada. **Es el modo al arrancar** |
| `seguir` | Se acerca a la persona que estaba centrando hasta `DIST_OBJETIVO_M` (1 m) |
| `seguir 1.5` | Igual, pero se queda a 1,5 m |
| `dist 0.8` | Cambia la distancia sin cambiar de modo (entre 0,4 y 4 m) |
| `parar` | Ruedas quietas; el script sigue corriendo |
| `ayuda` | Lista de comandos |

### Cómo decide

Error $e$ = ángulo de la persona en grados (+ = izquierda). Giro:

$$\text{giro} = \operatorname{clip}\left(K\,e,\ -G_{max},\ G_{max}\right)$$

con $K$ = `GANANCIA` y $G_{max}$ = `GIRO_MAX`. Deja de girar con $|e| < 4^\circ$ y no vuelve a girar hasta $|e| > 8^\circ$, para que no tiemble.

Avance (solo en `seguir`), con $d$ la distancia medida por la lidar y $d_{obj}$ la elegida:

$$\text{avance} = \operatorname{clip}\left(K_d\,(d - d_{obj}),\ V_{min},\ V_{max}\right)\cdot \max\left(0,\ 1 - \frac{|e|}{30^\circ}\right)$$

con $K_d$ = `GANANCIA_DIST`. Arranca solo si $d - d_{obj} > 0{,}10\ \text{m}$ y nunca va marcha atrás.
Con la persona a más de 30° primero gira y luego avanza.

- **Sin distancia de la lidar no avanza**, solo gira. Por eso funciona sin lidar, pero solo en modo giro.
- **Freno:** si la lidar ve algo en un pasillo de 25 cm de ancho a menos de 35 cm por delante, no avanza.
- **Con varias personas** sigue a la más parecida, en ángulo y distancia, a la de la detección anterior. No reconoce caras ni ropa.
- **Se para solo** si pierde a la persona más de 1 s, con Ctrl+C, si se cae el SSH o si hay un error en el control.

### Ajustes (arriba del archivo)

| Variable | Valor | Para qué |
|---|---|---|
| `GANANCIA` | 25 | Giro por grado de error. Se queda corto → súbela (40). Oscila → bájala |
| `GIRO_MAX` | 1000 | Velocidad máxima de cada rueda al girar |
| `INVERTIR_GIRO` | `True` | Probado el 5/12: con `False` giraba hacia el lado contrario |
| `DIST_OBJETIVO_M` | 1.0 | Distancia por defecto en `seguir` |
| `GANANCIA_DIST`, `VEL_MIN`, `VEL_MAX` | 3000, 300, 2000 | Velocidad de avance |
| `ANGULO_AVANCE_DEG` | 30 | Con la persona más torcida que esto no avanza |
| `FRENO_M` | 0.35 | Distancia del freno. 0 lo desactiva (si la lidar ve piezas del propio conejo) |
| `INVERTIR_AVANCE` | `False` | Ponlo a `True` si en `seguir` las ruedas van hacia atrás |
| `USAR_ANGULO_LIDAR` | `False` | `True` usa el ángulo de la lidar (solo con `camara_lidar.py` calibrado) |

**Primera prueba de `seguir` pendiente:** conejo levantado, persona centrada a ~2 m. Las dos ruedas deben ir hacia delante y pararse al acercarte a 1 m.

## `camara_lidar.py`

```
python3 camara_lidar.py                 # lidar en /dev/ttyUSB0
python3 camara_lidar.py /dev/ttyUSB1    # otro puerto (ls /dev/ttyUSB*)
```

- `http://<IP>:8000`: cámara con la persona + la lidar vista desde arriba.
- `http://<IP>:8000/persona`: JSON con `persona`, `confianza`, `angulo_deg`, `distancia_m`, `altura`, `puntos`, `lidar_hz`.
- No mueve las ruedas: se puede usar con el conejo en el suelo sin riesgo.
- Sin lidar funciona igual, solo con la cámara (la distancia sale `null`).

Cómo junta los sensores: la cámara dice si hay persona y en qué dirección (centro del recuadro → ángulo);
la lidar mide la distancia con los puntos que caen dentro del 60 % central del ancho del recuadro.

**Calibración pendiente** (constantes arriba del archivo):

| Variable | Qué es |
|---|---|
| `FOV_H_DEG` | Campo de visión horizontal de la cámara (100° provisional, hay que medirlo) |
| `DESFASE_DEG` | Hacia dónde mira la cámara respecto al 0 de la lidar. La vista de la lidar ayuda: con un objeto centrado en la imagen, el ángulo "desde la cámara" es el desfase |
| `CAM_X_M`, `CAM_Y_M` | Posición de la cámara respecto al centro de la lidar, para corregir el paralaje. Montada: 0.052 m delante y ±0.034 m al lado (+ ojo izquierdo, − ojo derecho) |

## Cambios del 5/12 (Miguel)

- **Nuevos:** `camara_lidar.py` y `motor_radar_cam.py`.
- **`ver_camara.py`, `ver_persona.py`, `seguir_persona.py` y `kaira_server.py`:**
  - La cámara se abre a 1280×720 MJPG, con el campo de visión completo. Antes, 640×480 recortaba el centro.
  - Al navegador o a la app se manda una imagen reducida (`ANCHO_WEB`; en `kaira_server.py`, `ANCHO_APP` = 640).
  - En los tres scripts de navegador, la página escala el vídeo sin deformarlo y al arrancar se imprime la IP real de la Pi
    (antes ponía `antareshost.local` o `<IP-de-la-Pi>`).
  - En la app (`app/src/pantallas/Inicio.js`), el recuadro del vídeo pasa de 4:3 a 16:9 para que no se deforme.
  - La lógica de control de Martin no ha cambiado.
- **Hay que reajustar `ALTURA_OBJETIVO` en `seguir_persona.py` y `kaira_server.py`.** Con el campo completo la persona se ve
  más pequeña, así que con 0.6 el conejo se acerca más que antes. `seguir_persona.py` ahora muestra `altura` en el vídeo:
  ponte a la distancia a la que debe parar y copia ese valor.

## Problemas conocidos

- **`AVISO: la rueda ID x no responde`** al arrancar `motor_radar_cam.py`: con la resistencia de 1 kΩ, leer la respuesta
  del servo a veces falla, pero mandarle órdenes funciona. Si las ruedas se mueven, ignóralo. Si no se mueven: `python3 motor_test.py scan`.
- **`terminate called without an active exception`, `FATAL: exception not rethrown` o `Aborted` al pulsar Ctrl+C:** son
  hilos de OpenCV al cerrarse Python. Sale después de parar las ruedas: es inofensivo.
- **`seguir_persona.py`:** sigue a la persona más grande de la imagen, así que puede saltar entre dos personas. Además, al salir,
  su hilo de seguimiento podría mandar una orden justo después de `parar()`, y los STS3215 mantienen la última velocidad.
  `motor_radar_cam.py` ya resuelve los dos problemas.

## Para asistentes de IA

- Respeta las convenciones de arriba: ángulos con + = izquierda, rueda izquierda = ID 2, signo de la derecha invertido, un solo script a la vez.
- No cambies valores marcados como "probado" (por ejemplo `INVERTIR_GIRO = True` en `motor_radar_cam.py`) sin probarlo con el hardware.
- Prueba primero sin mover nada: `--sin-motores` en `motor_radar_cam.py`, `--sim` en `kaira_server.py`.
- Los ajustes van como constantes en MAYÚSCULAS arriba de cada archivo, con un comentario que diga para qué sirven.
- No subas los `MobileNetSSD_deploy.*`. Git guarda los archivos con LF; en Windows se ven con CRLF.
