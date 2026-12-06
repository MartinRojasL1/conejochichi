# Kaira 🐰

Robotic companion bunny (hackathon project): it dispenses pills by lifting its tail, follows the person using its camera, and more.

Team: Hernán (mechanics) · Juan Pablo (electronics) · Miguel (vision/AI) · Martin (brain, sound, demo).

## Folders

| Folder | Contents |
| --- | --- |
| `pi/` | Code that runs on the Raspberry Pi 5 |
| `app/` | Mobile app (Expo Go) |
| `cad/` | Test base for 3D printing |
| `antiguo/` | First skeleton (F0). No longer used, kept for reference |

### `pi/`

| File | Purpose | Status |
| --- | --- | --- |
| `kaira_server.py` | **Main program**: following + pills + API for the app (port 8080) | Testing |
| `motor_radar_cam.py` | Following with camera + lidar: starts by only rotating; with the `seguir` (follow) command it approaches the person up to the chosen distance (port 8000) | Rotation tested; `seguir` in testing |
| `camara_lidar.py` | Person (camera) + distance (lidar) and calibration; used by `motor_radar_cam.py` (port 8000) | Works |
| `seguir_persona.py` | Follows the person with camera + wheels | Works, being tuned |
| `motor_test.py` | Test for the STS3215 motors and servos (by Juan Pablo) | Works |
| `ver_persona.py` | Detects people and shows them in the browser (port 8000) | Works |
| `ver_camara.py` | Shows the camera feed in the browser (port 8000) | Works |
| `pastilla_hora.py` | First version: releases the pill at a set time (port 8080) | Works |
| `prueba_cola.py` | Moves the tail servo (GPIO12) | Works |

**What each script does, how to use it, and the conventions (wheel IDs, angles, ports): [`pi/README.md`](pi/README.md).**

The vision model files are **not on GitHub** (they are too large). On the Pi, inside `pi/`:

```
wget https://raw.githubusercontent.com/djmv/MobilNet_SSD_opencv/master/MobileNetSSD_deploy.prototxt
wget https://github.com/djmv/MobilNet_SSD_opencv/raw/master/MobileNetSSD_deploy.caffemodel
```

Run:

```
cd pi
python3 kaira_server.py        # on the Pi
python3 kaira_server.py --sim  # on a laptop, without hardware
```

### `app/`

```
cd app
npm install
npx expo install react-native-webview expo-notifications
npx expo start
```

Scan the QR code with Expo Go and enter the Pi's IP address in Settings (the gear icon at the top right).

#### What the app uses from the Pi

| What | Where | Format |
| --- | --- | --- |
| Dance | `POST /bailar` | returns `{"ok": true}`; while dancing, `/estado` → `"estado": "BAILANDO"` |

App reminders (local notifications): 1 minute before each dose and at the time of the dose.
The Instagram / pee feature was removed from the app (there was no time to build the pee mechanism).

YouTube Link: https://youtube.com/shorts/JPaLxl7Zgg4?is=y15v2bS6rpMNNMpg
