# Kaira 🐰

Conejo robot de compañía (hackathon): da pastillas levantando la cola, sigue a la persona con la cámara, y más.

Equipo: Hernán (mecánica) · Juan Pablo (electrónica) · Miguel (visión/IA) · Martin (cerebro, sonido, demo).

## Carpetas

| Carpeta | Qué hay |
| --- | --- |
| `pi/` | Código que corre en la Raspberry Pi 5 |
| `app/` | App del móvil (Expo Go) |
| `cad/` | Base de prueba para imprimir en 3D |
| `antiguo/` | Primer esqueleto (F0). Ya no se usa, se guarda de referencia |

### `pi/`

| Archivo | Para qué | Estado |
| --- | --- | --- |
| `kaira_server.py` | **Programa principal**: seguir + pastillas + API para la app (puerto 8080) | En pruebas |
| `motor_radar_cam.py` | Seguir con cámara + lidar: arranca solo girando; con la orden `seguir` se acerca hasta la distancia elegida (puerto 8000) | Giro probado; `seguir` en pruebas |
| `camara_lidar.py` | Persona (cámara) + distancia (lidar) y calibración; lo usa `motor_radar_cam.py` (puerto 8000) | Funciona |
| `seguir_persona.py` | Seguir a la persona con cámara + ruedas | Funciona, se está afinando |
| `motor_test.py` | Test de motores STS3215 y servos (de Juan Pablo) | Funciona |
| `ver_persona.py` | Detecta personas y lo muestra en el navegador (puerto 8000) | Funciona |
| `ver_camara.py` | Ver la cámara en el navegador (puerto 8000) | Funciona |
| `pastilla_hora.py` | Primera versión: suelta la pastilla a una hora (puerto 8080) | Funciona |
| `prueba_cola.py` | Mueve el servo de la cola (GPIO12) | Funciona |

**Qué hace cada script, cómo usarlo y las convenciones (IDs de las ruedas, ángulos, puertos): [`pi/README.md`](pi/README.md).**

Los archivos del modelo de visión **no están en GitHub** (pesan mucho). En la Pi, dentro de `pi/`:

```
wget https://raw.githubusercontent.com/djmv/MobilNet_SSD_opencv/master/MobileNetSSD_deploy.prototxt
wget https://github.com/djmv/MobilNet_SSD_opencv/raw/master/MobileNetSSD_deploy.caffemodel
```

Arrancar:

```
cd pi
python3 kaira_server.py        # en la Pi
python3 kaira_server.py --sim  # en el portátil, sin hardware
```

### `app/`

```
cd app
npm install
npx expo install react-native-webview expo-notifications
npx expo start
```

Escanea el QR con Expo Go y pon la IP de la Pi en Ajustes (la rueda arriba a la derecha).

#### Lo que la app necesita de la Pi (nuevo)

La app ya está lista para esto; si la Pi aún no lo tiene, enseña "falta en la Pi" y no se rompe.
Instrucciones completas (Atajos del iPhone + ntfy) en Notion → Components → "App: Instagram y avisos".

| Qué | Dónde | Formato |
| --- | --- | --- |
| Bailar | `POST /bailar` | responde `{"ok": true}`; mientras baila, `/estado` → `"estado": "BAILANDO"` |
| Instagram abierta/cerrada (lo manda el Atajo del iPhone) | `POST /instagram` | cuerpo `{"abierta": true}` o `{"abierta": false}` |
| Tiempo en Instagram | `GET /estado` → campo nuevo `movil` | `{"fuera": true, "segundos": 236, "limite": 300}` (fuera = Instagram abierta) |
| Cambiar el límite | `POST /movil` | cuerpo `{"limite": 300}` (segundos; la app ofrece 30 s, 5, 15 y 30 min) |
| Estados nuevos | `GET /estado` → `estado` | `"AVISO"` (falta 1 min para el pipí) y `"PIPI"` (lo está haciendo) |
| Aviso al móvil | Pi → `https://ntfy.sh/<canal>` | 1 min antes del límite y al hacer pipí (llega aunque estés en Instagram) |

Avisos de la app (notificaciones locales):
- 1 minuto antes de cada toma y a la hora de la toma.
- "¡Voy a hacer pipí!" 1 minuto antes del límite, si la app vio que Instagram estaba abierta (el aviso fiable es el de ntfy desde la Pi).
