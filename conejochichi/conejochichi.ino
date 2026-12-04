// =====================================================================
// main.cpp — Kaira. Solo arranca los módulos y los llama en cada vuelta.
// Regla: NADA puede bloquear el loop (salvo pastilla/pipí, que paran el conejo).
// =====================================================================
#include <Arduino.h>
#include "config.h"
#include "consola.h"
#include "kaira.h"
#include "motores.h"
#include "seguir.h"
#include "sonido.h"
#include "web.h"

void setup() {
  Serial.begin(115200);
  delay(1500);                      // tiempo para abrir el monitor serie
  Serial.println("\n=== Kaira arrancando === (escribe HELP)");
  motoresBegin();
  seguirBegin();
  sonidoBegin();
  webBegin();
  kairaBegin();
}

void loop() {
  lidarUpdate();      // C
  consolaUpdate();    // D
  kairaUpdate();      // D: decide
  sonidoUpdate();     // D
  motoresUpdate();    // B: parada de seguridad
  webUpdate();        // D
}
