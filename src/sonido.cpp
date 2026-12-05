// =====================================================================
// sonido.cpp — DUEÑO: D.  Melodías con tone() sin bloquear.
// Cada melodía es una lista de notas {frecuencia Hz, duración ms}; 0 Hz = silencio,
// y la nota {0, 0} marca el final.
// =====================================================================
#include "sonido.h"
#include "config.h"

struct Nota { uint16_t freq; uint16_t ms; };

static const Nota FELIZ[]    = {{784, 110}, {988, 110}, {1175, 110}, {1568, 220}, {0, 0}};
static const Nota PASTILLA[] = {{1047, 150}, {0, 60}, {1047, 150}, {0, 60}, {1319, 300}, {0, 0}};
static const Nota ENFADO[]   = {{220, 200}, {196, 200}, {175, 400}, {0, 0}};
static const Nota PIPI[]     = {{1568, 80}, {1397, 80}, {1245, 80}, {1175, 80}, {1047, 80},
                                {988, 80}, {880, 80}, {784, 160}, {0, 0}};
static const Nota BAILE[]    = {{523, 150}, {659, 150}, {784, 150}, {659, 150}, {523, 150}, {659, 150},
                                {784, 150}, {1047, 300}, {0, 100}, {784, 150}, {1047, 400}, {0, 0}};

static const Nota* actual = nullptr;
static uint8_t indice = 0;
static uint32_t inicioNota = 0;

static const Nota* melodia(Sonido s) {
  switch (s) {
    case Sonido::Feliz:    return FELIZ;
    case Sonido::Pastilla: return PASTILLA;
    case Sonido::Enfado:   return ENFADO;
    case Sonido::Pipi:     return PIPI;
    case Sonido::Baile:    return BAILE;
  }
  return nullptr;
}

static void empezarNota() {
  const Nota& n = actual[indice];
  if (n.ms == 0) {                 // fin de la melodía
    noTone(PIN_ALTAVOZ);
    actual = nullptr;
    return;
  }
  if (n.freq) tone(PIN_ALTAVOZ, n.freq);
  else noTone(PIN_ALTAVOZ);
  inicioNota = millis();
}

void sonidoBegin() {
  pinMode(PIN_ALTAVOZ, OUTPUT);
  noTone(PIN_ALTAVOZ);
}

void playSound(Sonido s) {
  actual = melodia(s);
  indice = 0;
  if (actual) empezarNota();
}

void sonidoUpdate() {
  if (!actual) return;
  if (millis() - inicioNota >= actual[indice].ms) {
    indice++;
    empezarNota();
  }
}

bool sonidoOcupado() { return actual != nullptr; }
