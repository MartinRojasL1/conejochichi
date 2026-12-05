#pragma once
// =====================================================================
// motores.h — CONTRATO de B (Electrónica y motores).
// Cambiar una firma = hablarlo antes en el check-in.
// =====================================================================

void motoresBegin();
void motoresUpdate();               // llamar en cada loop(): parada de seguridad

// Velocidad de rueda izquierda/derecha, de -1000 a 1000.
// Hay que llamarla de forma continua: si pasan DRIVE_TIMEOUT_MS sin llamarla, las ruedas paran.
void drive(int left, int right);
void stopAll();                     // para ruedas al instante

void tail(int grados);              // cola: 0 abajo, 90 arriba
bool dispensePill();                // cola arriba -> suelta 1 pastilla -> cola abajo. true al terminar (bloquea ~1 s)
void pee(int ms);                   // empuja la jeringa durante ms (bloquea)
void wiggle(int n);                 // mueve la cola n veces (bloquea)
