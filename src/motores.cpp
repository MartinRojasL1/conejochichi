// =====================================================================
// motores.cpp — DUEÑO: B.  Ahora es una versión SIMULADA que solo imprime.
// B la sustituye por la real (librería Feetech) sin cambiar motores.h.
// =====================================================================
#include "motores.h"
#include "config.h"

static int ultL = 0, ultR = 0;
static uint32_t ultimoDrive = 0;
static int ultCola = -1;

void motoresBegin() {
  // TODO(B): Serial1.begin(SERVO_BAUD, SERIAL_8N1, PIN_SERVO_RX, PIN_SERVO_TX);
  // TODO(B): ruedas (ID_RUEDA_IZQ, ID_RUEDA_DER) en modo rueda / velocidad continua.
  Serial.println("[motores] SIMULADO: solo imprime, no mueve nada");
}

void motoresUpdate() {
  if ((ultL || ultR) && millis() - ultimoDrive > DRIVE_TIMEOUT_MS) {
    ultL = ultR = 0;
    Serial.println("[motores] parada de seguridad (no llega drive)");
  }
}

void drive(int left, int right) {
  left = constrain(left, -1000, 1000);
  right = constrain(right, -1000, 1000);
  ultimoDrive = millis();
  if (left != ultL || right != ultR) {    // imprimir solo cambios
    Serial.printf("[motores] drive %d %d\n", left, right);
    ultL = left;
    ultR = right;
  }
}

void stopAll() {
  if (ultL || ultR) Serial.println("[motores] stop");
  ultL = ultR = 0;
}

void tail(int grados) {
  grados = constrain(grados, 0, 90);
  if (grados != ultCola) {
    Serial.printf("[motores] cola %d\n", grados);
    ultCola = grados;
  }
}

bool dispensePill() {
  stopAll();
  tail(90);
  delay(400);
  Serial.println("[motores] *suelta una pastilla*");
  delay(400);
  tail(0);
  return true;
}

void pee(int ms) {
  stopAll();
  Serial.printf("[motores] *pipí durante %d ms*\n", ms);
  delay(ms);
}

void wiggle(int n) {
  for (int i = 0; i < n; i++) {
    tail(70);
    delay(150);
    tail(10);
    delay(150);
  }
}
