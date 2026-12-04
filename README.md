# Kaira 🐰 — el conejo que te cuida

Conejo robot para casa: te da las pastillas a su hora, se mea si tu móvil pasa demasiado tiempo fuera de su camita, te sigue por casa y baila cuando vuelves. **Todo es automático.** Corre en una **Raspberry Pi 5** dentro del conejo, en Python, sin portátil y sin internet. El Wi-Fi de casa es opcional.

## Arrancar

**En cualquier ordenador (simulado, sin hardware):**

```bash
python main.py --sim
```

Escribe `HELP` para ver los comandos.

**En la Raspberry Pi 5:**

```bash
sudo apt install -y python3-gpiozero python3-lgpio python3-serial
python main.py
```

## Quién toca qué

| Archivo | Dueño | Qué hace | Estado |
| --- | --- | --- | --- |
| `config.py` | todos (avisar en el check-in) | pines, puertos, IDs y tiempos | pines provisionales |
| `motores.py` | **B** | ruedas, cola-dispensador, pipí | simulado: solo imprime |
| `seguir.py` | **C** | lidar: ¿hay alguien?, ¿dónde?, seguirle | simulado desde la consola |
| `ia_piernas.py` | **IA** (con C) | reconoce piernas en una vuelta del lidar | vacío |
| `kaira.py` | **D** | el cerebro: decide qué hace el conejo | funcionando |
| `sonido.py` | **D** | 5 melodías con el buzzer | funcionando |
| `consola.py` | **D** | comandos de prueba por teclado | funcionando |
| `web.py` | **D** | página de configuración (F3) | vacío |
| `main.py` | **D** | arranca todo y repite el bucle | funcionando |

## Reglas

1. Cada uno edita **solo sus archivos**. Los nombres de las funciones públicas son el **contrato**: no se cambian sin hablarlo.
2. **Nada bloquea el bucle**: sin `time.sleep()` largos. Si algo tarda (como leer el lidar), va en su propio hilo. Excepción: `dispense_pill()`, `pee()` y `wiggle()`, que paran el conejo mientras actúan.
3. **Solo `kaira.py` mueve las ruedas.** `seguir.py` sugiere velocidades con `follow_command()`.
4. `main` siempre funciona: trabaja en tu rama y fusiona lo que ya probaste.

## Cómo funciona

`main.py` repite 50 veces por segundo: **mirar** (lidar) → **escuchar** (consola) → **decidir** (kaira) → **sonar** → **seguridad de ruedas** → **web**.

`kaira.py` siempre está en uno de 5 estados:

```
ESPERANDO --(hora programada)--> PASTILLA --(melodía + pastilla)--> ESPERANDO
ESPERANDO --(móvil fuera > X)--> ENFADADO --(2 s)--> PIPI ---------> ESPERANDO
ESPERANDO --(vuelves a casa)---> BAILANDO --(6 s)------------------> ESPERANDO
En ESPERANDO, si hay alguien delante, lo sigue.
```

Los tiempos están en `config.py` (demo: 30 s de móvil fuera; en casa serían 30 min).

## Probar sin el resto del equipo

| Quiero probar… | Comandos |
| --- | --- |
| Servos (B) | `MANUAL`, `DRIVE 300 300`, `STOP`, `TAIL 80`, `PILL`, `PEE 1.5`, `WIGGLE 3`, `AUTO` |
| Seguimiento (C) | `PERSON 20 1.5` (20° a la izquierda, 1,5 m), `NOPERSON` |
| Pipí (D) | `PHONE OUT`, esperar 30 s, `PHONE IN` |
| Pastillas (D) | `PILLNOW`, o `SCHED 0 09:00` + `TIME 09:00` |
| Baile (D) | `DANCE`, o `PERSON` → `NOPERSON` 1 min → `PERSON` |
| Todo | `STATE` |

## Conexiones (provisionales, ver `config.py`)

| Qué | Dónde | Notas |
| --- | --- | --- |
| Driver Waveshare (ruedas STS3215, IDs 1 y 2) | USB → `/dev/ttyACM0` | 1 Mbaud |
| RPLIDAR C1 | USB → `/dev/ttyUSB0` | 460800 baudios |
| Servo cola + dispensador | GPIO 12 | PWM por hardware |
| Servo pipí | GPIO 13 | PWM por hardware |
| Buzzer | GPIO 21 | passive buzzer del sensor kit |
| Sensor de la camita | GPIO 17 | detecta solo el móvil (luz o peso) |
