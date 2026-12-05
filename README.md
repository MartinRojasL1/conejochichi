# Kaira 🐰 — firmware del conejo

Conejo robot que cuida tus hábitos: pastillas a su hora, camita para el móvil (si lo sacas demasiado, se mea), te sigue por casa con un lidar y baila cuando vuelves. Todo corre en una **Arduino Nano ESP32** dentro del conejo: funciona sin portátil y sin internet. El Wi-Fi de casa es opcional.

## Empezar

1. Instala [PlatformIO](https://platformio.org/install/ide?install=vscode) (extensión de VS Code).
2. Abre esta carpeta, conecta la Nano ESP32 por USB-C y pulsa **Upload** (o `pio run -t upload`).
3. Abre el **Monitor serie** (115200) y escribe `HELP`.

Si la placa no aparece para subir: doble clic rápido en el botón de reset de la Nano ESP32 (modo bootloader) y vuelve a subir.

## Quién toca qué

| Archivo | Dueño | Estado |
| --- | --- | --- |
| `include/config.h` | todos (avisar en el check-in) | pines provisionales |
| `src/motores.cpp` | **B** | simulado: solo imprime |
| `src/seguir.cpp` | **C** | simulado: persona desde la consola |
| `src/kaira.cpp` | **D** | máquina de estados funcionando |
| `src/sonido.cpp` | **D** | 5 melodías funcionando |
| `src/consola.cpp` | **D** | comandos de prueba funcionando |
| `src/web.cpp` | **D** | vacío (F3) |
| `include/*.h` | **contrato**: no se cambia sin hablarlo | congelado en H2 |

Reglas:

- Cada uno edita **solo sus `.cpp`**. Los `.h` son el contrato entre módulos.
- **Nada bloquea el `loop()`**: sin `delay()` largos ni esperas. Excepción: `dispensePill()`, `pee()` y `wiggle()`, que paran el conejo mientras actúan.
- **Solo `kaira.cpp` llama a `drive()`**. `seguir.cpp` sugiere velocidades con `followCommand()`.
- `main` siempre compila y funciona: trabaja en tu rama y fusiona lo que ya probaste en el conejo.

## Probar sin el resto del equipo

Todo arranca en modo simulado, así que cada uno puede probar su parte desde el primer minuto.

| Quiero probar… | Comandos |
| --- | --- |
| Servos (B) | `MANUAL`, `DRIVE 300 300`, `STOP`, `TAIL 80`, `PILL`, `PEE 1500`, `WIGGLE 3`, `AUTO` |
| Seguimiento (C/D) | `PERSON 20 1.5` (20° a la izquierda, 1,5 m), `NOPERSON` |
| Pipí (D) | `PHONE OUT`, esperar 30 s, `PHONE IN` |
| Pastillas (D) | `PILLNOW`, o `TIME 2026-12-05 08:59` + `SCHED 0 09:00` y esperar |
| Baile (D) | `DANCE`, o `PERSON` → `NOPERSON` 1 min → `PERSON` |
| Todo | `STATE` |

## Pines (provisionales, ver `config.h`)

| Función | Pin | Notas |
| --- | --- | --- |
| Bus de servos RX / TX | D0 / D1 | `Serial1`, 1 Mbaud, al driver Waveshare |
| Lidar RX / TX | D5 / D6 | `Serial2`, 460800 baudios. Comprobar niveles de señal del C1 |
| Camita del móvil | D7 | pulsador a GND (`CAMITA_CONECTADA = true` al montarla) |
| Botón pastilla / bailar | D8 / D9 | pulsador a GND |
| Altavoz | D10 | tono → resistencia 1 kΩ + condensador 100 nF → jack |

La Nano ESP32 habla con el ordenador por su USB nativo, así que `Serial1` y `Serial2` quedan libres para los servos y el lidar.

## Comportamiento (`kaira.cpp`)

```
ESPERANDO --(hora o botón)--------> PASTILLA --(melodía + pastilla)--> ESPERANDO
ESPERANDO --(móvil fuera > 30 s)--> ENFADADO --(2 s)--> PIPI ---------> ESPERANDO
ESPERANDO --(vuelves o botón)-----> BAILANDO --(6 s)------------------> ESPERANDO
En ESPERANDO, si hay alguien delante, lo sigue.
```

Los tiempos están en `config.h` (en la demo, 30 s de móvil fuera; en casa serían 30 min).
