# Demo de Conejochichi — chuleta

## LO ÚNICO QUE HAY QUE HACER
1. Conejo encendido (batería de motores puesta, cámara y lidar enchufadas) y PC en **la misma Wi‑Fi**.
2. Doble clic en **INICIAR DEMO Conejochichi** (escritorio) o en `demo\INICIAR_DEMO.bat`.
   Solo: actualiza el código, **busca la Pi**, abre la app con su IP, arranca el conejo y abre el menú.
3. Pon la **contraseña de la Pi** cuando la pida.
4. Escanea el **QR** de la ventana "App Conejochichi" con el móvil. La app ya va a la Pi.
5. Demo con la app (o con el menú). Si algo falla: menú **7** (lidar) o **M** (versión de Miguel).

---

## Antes de salir (en el PC)
- PC, móvil y Pi en **la misma Wi‑Fi**.
- Expo con la app nueva (deja la terminal abierta):
  ```
  cd C:\Users\j.velasquez.fixed-te\Downloads\conejochichi-push\app
  npx expo start -c
  ```
  Escanea el QR con el móvil. Si no conecta: `npx expo start -c --tunnel`.

## Al tener el conejo (1 comando)
Pi encendida y con la batería de los motores puesta; cámara y lidar enchufadas. En PowerShell:
```
cd C:\Users\j.velasquez.fixed-te\Downloads\conejochichi-push
powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1
```
Pide la contraseña de la Pi una vez. Tiene que acabar en **LISTO** y **[OK] La Pi responde**.
En la app: ⚙️ Settings → la IP que dice → la tarjeta MOVEMENT sale en **STOPPED**.

| Si pasa esto | Haz esto |
|---|---|
| `No llego a la Pi` | En la Pi `hostname -I` y repite con `-Ip <IP>` |
| `[FALLO] camara USB` | Enchufa la cámara (u otro USB) y repite el comando |
| La imagen sale en un círculo raro o cortada | Repite con `-Ventana off` (imagen entera) |
| El centro de la imagen sale blanco | Repite con `-Exposicion 150` (más bajo = más oscuro: 100, 50…) |
| Ver qué pasa | `...preparar_demo.ps1 -Accion estado` |
| Parar el conejo | Botón **Stop** en la app, o `...preparar_demo.ps1 -Accion stop` |
| Cerrar el programa del todo | `...preparar_demo.ps1 -Accion parar` |

## Durante la demo (en la app)
1. Empieza en **Stop** (motores sueltos).
2. **Watch**: gira y mueve la cabeza para mirarte, sin acercarse.
3. **Follow**: se acerca hasta la distancia elegida (0.6 / 1.0 / 1.5 / 2.0 m).
4. **Stop** (rojo) en cualquier momento.
5. **Pills**: "Pill now" suelta una pastilla con la cola.

## Plan B: solo lidar (si la cámara falla o no te sigue)
Es el modo de Miguel. No hace falta reiniciar nada: es otro botón.
1. Ponte **delante** del conejo, entre 0,4 y 2 m.
2. En la app: **📡 Lidar follow**. Sigue lo más cercano que tenga delante.
3. Si te pierde: vuelve a ponerte delante y pulsa **Lidar follow** otra vez.
4. Ojo: no distingue personas de sillas; que no haya nada más cerca que tú.

Sin la app (desde el PC, sin contraseña):
```
powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion lidar
powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion lidar -Distancia 1.5
powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -Accion stop
```
Si la cámara no está enchufada, el conejo arranca igual (sin vídeo) y el comando lo avisa: usa este plan B.

## Plan C: la versión de Miguel tal cual (si lo nuevo falla)
Lo de la app (botones de movimiento) y el recorte del ojo no se probaron con el robot. Si algo va mal:
- Menú: **M**, o `powershell -ExecutionPolicy Bypass -File demo\preparar_demo.ps1 -VersionMiguel`
- Instala `kaira_server.py` y `camara_lidar.py` del commit de Miguel (`dc585ac`) y abre **su terminal**
  en la Pi (pide la contraseña dos veces). Ahí se escribe: `observar`, `seguir`, `seguir 1.5`, `lidar`, `stop`.
- La app sirve para pastillas y vídeo, no para moverlo. **No cierres esa ventana**: al cerrarla se para.
- Para volver a lo nuevo: menú **1**.
