#!/usr/bin/env python3
"""
KA:IGNITE bunny - motor test for Raspberry Pi 5

Wiring (see Notion -> Components -> Cableado Raspberry Pi 5):
  Bus servos (Feetech STS3215):  GPIO14 (pin 8, TX) -> 1 kOhm -> servo DATA
                                 GPIO15 (pin 10, RX) -> servo DATA (direct)
  PWM servos:                    GPIO12 (pin 32), GPIO13 (pin 33) -> servo signal
  Power:                         servo V+ -> 5 V rail (power bank), servo GND -> GND rail
                                 GND rail -> Pi pin 6   (NEVER connect the rail to Pi 5 V pins)

One-time Pi setup:
  1. echo "dtparam=uart0=on" | sudo tee -a /boot/firmware/config.txt
  2. Remove "console=serial0,115200" from /boot/firmware/cmdline.txt if it is there
  3. sudo reboot
  4. ls -l /dev/ttyAMA0          (must exist)
  5. sudo apt install -y python3-serial python3-gpiozero python3-lgpio

Usage:
  python3 motor_test.py scan                  # find bus servos (IDs 0-20)
  python3 motor_test.py setid 1 2             # change ID 1 -> 2  (ONLY ONE servo plugged in!)
  python3 motor_test.py wheel 1               # put servo 1 in wheel (continuous) mode
  python3 motor_test.py spin 1 800 2          # spin servo 1 at speed 800 for 2 s (negative = reverse)
  python3 motor_test.py drive 600 2           # both wheels (IDs 1 and 2) forward for 2 s
  python3 motor_test.py pwm                   # sweep the PWM servos on GPIO12 and GPIO13
  python3 motor_test.py all                   # scan + spin wheels + sweep PWM servos

  Later, with the Waveshare board on USB instead of the 1 kOhm trick:
  python3 motor_test.py --port /dev/ttyACM0 scan    (check the name with: ls /dev/ttyACM* /dev/ttyUSB*)

NOTE: new STS3215 servos all come with ID 1. Two servos with the same ID on the
bus will garble every answer -> set IDs with only one servo connected.
"""

import sys
import time

PORT = "/dev/ttyAMA0"   # UART0 on GPIO14/15 (Pi 5). Fallback: "/dev/serial0"
BAUD = 1_000_000        # STS3215 factory default

# STS3215 registers
REG_ID = 5
REG_MODE = 33           # 0 = position (servo), 1 = wheel (continuous speed)
REG_TORQUE = 40
REG_ACC = 41
REG_GOAL_SPEED = 46
REG_LOCK = 55           # 0 = EEPROM unlocked, 1 = locked
REG_POS = 56
REG_VOLT = 62
REG_TEMP = 63

INST_PING, INST_READ, INST_WRITE = 0x01, 0x02, 0x03

WHEEL_LEFT, WHEEL_RIGHT = 1, 2
PWM_PINS = [12, 13]


# ---------------------------------------------------------------- bus servos
class STSBus:
    def __init__(self, port=PORT, baud=BAUD):
        import serial
        self.ser = serial.Serial(port, baud, timeout=0.02)

    @staticmethod
    def _packet(sid, inst, params=()):
        length = len(params) + 2
        chk = (~(sid + length + inst + sum(params))) & 0xFF
        return bytes([0xFF, 0xFF, sid, length, inst, *params, chk])

    def _txrx(self, sid, inst, params=(), expect_reply=True):
        pkt = self._packet(sid, inst, params)
        self.ser.reset_input_buffer()
        self.ser.write(pkt)
        self.ser.flush()
        buf = self.ser.read(256)                      # everything until the line goes quiet
        # 1 kOhm trick: the Pi hears its own bytes first -> drop the echo
        # (with the Waveshare board there is no echo, so nothing is dropped)
        if buf.startswith(pkt):
            buf = buf[len(pkt):]
        if not expect_reply:
            return None
        i = buf.find(b"\xff\xff")
        if i < 0 or len(buf) < i + 4:
            return None
        n = buf[i + 3]                                # ERR + params + CHK
        body = buf[i + 2:i + 4 + n]                   # ID LEN ERR params CHK
        if len(body) < n + 2 or ((~sum(body[:-1])) & 0xFF) != body[-1]:
            return None
        return list(body[3:-1])                       # params only

    def ping(self, sid):
        return self._txrx(sid, INST_PING) is not None

    def read(self, sid, addr, n):
        return self._txrx(sid, INST_READ, (addr, n))

    def write(self, sid, addr, data):
        return self._txrx(sid, INST_WRITE, (addr, *data))

    def write_eeprom(self, sid, addr, data):
        self.write(sid, REG_LOCK, [0])
        self.write(sid, addr, data)
        target = data[0] if addr == REG_ID else sid   # after an ID change the servo answers on the new ID
        self.write(target, REG_LOCK, [1])

    def info(self, sid):
        p = self.read(sid, REG_POS, 2)
        v = self.read(sid, REG_VOLT, 2)
        m = self.read(sid, REG_MODE, 1)
        pos = (p[0] | p[1] << 8) if p else None
        volt = v[0] / 10 if v else None
        temp = v[1] if v else None
        mode = {0: "servo", 1: "wheel"}.get(m[0], m[0]) if m else None
        return pos, volt, temp, mode

    def set_speed(self, sid, speed, acc=50):
        speed = max(-3000, min(3000, int(speed)))
        raw = (-speed | 0x8000) if speed < 0 else speed   # bit 15 = direction
        self.write(sid, REG_ACC, [acc])
        self.write(sid, REG_GOAL_SPEED, [raw & 0xFF, raw >> 8])

    def torque(self, sid, on=True):
        self.write(sid, REG_TORQUE, [1 if on else 0])


def cmd_scan(bus):
    print("Scanning IDs 0-20 ...")
    found = []
    for sid in range(0, 21):
        if bus.ping(sid):
            pos, volt, temp, mode = bus.info(sid)
            print(f"  ID {sid:2d}: pos={pos}  {volt} V  {temp} C  mode={mode}")
            found.append(sid)
    if not found:
        print("  Nothing found. Check: power on the 5 V rail, GND rail -> Pi pin 6,")
        print("  1 kOhm between GPIO14 and DATA, GPIO15 straight to DATA, /dev/ttyAMA0 exists.")
    return found


def cmd_setid(bus, old, new):
    if not bus.ping(old):
        print(f"No servo answers on ID {old}. Run 'scan' first.")
        return
    bus.write_eeprom(old, REG_ID, [new])
    time.sleep(0.1)
    print(f"ID {old} -> {new}: {'OK' if bus.ping(new) else 'FAILED'}")


def cmd_wheel(bus, sid):
    bus.torque(sid, False)
    bus.write_eeprom(sid, REG_MODE, [1])
    bus.torque(sid, True)
    print(f"Servo {sid} mode -> {bus.info(sid)[3]}")


def cmd_spin(bus, sid, speed, secs):
    bus.torque(sid, True)
    print(f"Servo {sid}: speed {speed} for {secs} s")
    bus.set_speed(sid, speed)
    time.sleep(secs)
    bus.set_speed(sid, 0)


def cmd_drive(bus, speed, secs):
    # wheels face opposite directions -> one of them runs mirrored
    print(f"Drive: speed {speed} for {secs} s")
    for sid in (WHEEL_LEFT, WHEEL_RIGHT):
        bus.torque(sid, True)
    bus.set_speed(WHEEL_LEFT, speed)
    bus.set_speed(WHEEL_RIGHT, -speed)
    time.sleep(secs)
    bus.set_speed(WHEEL_LEFT, 0)
    bus.set_speed(WHEEL_RIGHT, 0)


# ---------------------------------------------------------------- PWM servos
def cmd_pwm():
    from gpiozero import Servo
    servos = {pin: Servo(pin, min_pulse_width=0.5e-3, max_pulse_width=2.5e-3)
              for pin in PWM_PINS}
    try:
        for pin, s in servos.items():
            print(f"GPIO{pin}: min -> mid -> max -> mid")
            for value in (-1, 0, 1, 0):
                s.value = value
                time.sleep(0.8)
            s.detach()          # stop pulses -> no jitter / buzzing
    finally:
        for s in servos.values():
            s.close()


# ---------------------------------------------------------------- main
def main():
    args = sys.argv[1:]
    port = PORT
    if "--port" in args:                      # e.g. --port /dev/ttyACM0 for the Waveshare board via USB
        k = args.index("--port")
        port = args[k + 1]
        del args[k:k + 2]
    if not args:
        print(__doc__)
        return
    cmd = args[0]

    if cmd == "pwm":
        cmd_pwm()
        return

    bus = STSBus(port)
    try:
        if cmd == "scan":
            cmd_scan(bus)
        elif cmd == "setid":
            cmd_setid(bus, int(args[1]), int(args[2]))
        elif cmd == "wheel":
            cmd_wheel(bus, int(args[1]))
        elif cmd == "spin":
            cmd_spin(bus, int(args[1]), int(args[2]), float(args[3]))
        elif cmd == "drive":
            cmd_drive(bus, int(args[1]), float(args[2]))
        elif cmd == "all":
            found = cmd_scan(bus)
            for sid in found:
                cmd_spin(bus, sid, 600, 1.5)
                cmd_spin(bus, sid, -600, 1.5)
            cmd_pwm()
        else:
            print(__doc__)
    finally:
        for sid in (WHEEL_LEFT, WHEEL_RIGHT):
            try:
                bus.set_speed(sid, 0)
            except Exception:
                pass
        bus.ser.close()


if __name__ == "__main__":
    main()
