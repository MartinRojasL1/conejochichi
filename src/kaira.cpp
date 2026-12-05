// =====================================================================
// kaira.cpp — DUEÑO: D.  La máquina de estados del conejo.
//
//   ESPERANDO --(hora o botón)------> PASTILLA --(melodía + pastilla)--> ESPERANDO
//   ESPERANDO --(móvil fuera > X)---> ENFADADO --(protesta)--> PIPI ----> ESPERANDO
//   ESPERANDO --(vuelves o botón)---> BAILANDO --(6 s)-----------------> ESPERANDO
//   En ESPERANDO, si hay alguien, lo sigue (followCommand -> drive).
// =====================================================================
#include "kaira.h"
#include "config.h"
#include "motores.h"
#include "seguir.h"
#include "sonido.h"
#include <time.h>

enum class Estado { Esperando, Pastilla, Enfadado, Pipi, Bailando };

static Estado estado = Estado::Esperando;
static uint32_t estadoDesde = 0;
static bool pausa = false;
static bool seguirActivo = true;

// Peticiones pendientes
static bool pedirPastilla = false;
static bool pedirBaile = false;

// Horario de pastillas (D lo hace configurable desde la web en F3)
static HoraPastilla horario[MAX_PASTILLAS] = {{9, 0, true}, {21, 0, true}, {0, 0, false}, {0, 0, false}};
static int ultimoDiaDada[MAX_PASTILLAS] = {-1, -1, -1, -1};

// Camita del móvil
static int simCamita = -1;
static bool movilFuera = false;
static uint32_t movilFueraDesde = 0;
static bool huboPipi = false;
static uint32_t ultimoPipi = 0;

// Persona (para el baile de bienvenida)
static bool habiaPersona = false;
static uint32_t personaSeFue = 0;

// Botones
static bool prevPastilla = false, prevBailar = false;
static uint32_t ultimaLecturaBotones = 0;

// ---------------------------------------------------------------------
static const char* nombre(Estado e) {
  switch (e) {
    case Estado::Esperando: return "ESPERANDO";
    case Estado::Pastilla:  return "PASTILLA";
    case Estado::Enfadado:  return "ENFADADO";
    case Estado::Pipi:      return "PIPI";
    case Estado::Bailando:  return "BAILANDO";
  }
  return "?";
}

static void cambiar(Estado e) {
  estado = e;
  estadoDesde = millis();
  Serial.printf("[kaira] estado -> %s\n", nombre(e));
}

static bool flanco(int pin, bool& prev) {      // true solo al pulsar
  bool ahora = digitalRead(pin) == LOW;
  bool pulsado = ahora && !prev;
  prev = ahora;
  return pulsado;
}

static void leerBotones() {
  if (millis() - ultimaLecturaBotones < 20) return;   // antirrebote sencillo
  ultimaLecturaBotones = millis();
  if (flanco(PIN_BTN_PASTILLA, prevPastilla)) pedirPastilla = true;
  if (flanco(PIN_BTN_BAILAR, prevBailar)) pedirBaile = true;
}

static bool movilEnCama() {
  if (simCamita >= 0) return simCamita == 1;
  if (!CAMITA_CONECTADA) return true;
  return digitalRead(PIN_CAMITA) == LOW;
}

static void actualizarCamita(uint32_t ahora) {
  bool enCama = movilEnCama();
  if (!enCama && !movilFuera) {
    movilFuera = true;
    movilFueraDesde = ahora;
    Serial.println("[kaira] el móvil ha salido de la camita");
  } else if (enCama && movilFuera) {
    movilFuera = false;
    Serial.println("[kaira] el móvil vuelve a la camita");
    if (estado == Estado::Esperando) playSound(Sonido::Feliz);
  }
}

static void actualizarPersona(uint32_t ahora) {
  bool hay = personPresent();
  if (!hay && habiaPersona) personaSeFue = ahora;
  if (hay && !habiaPersona && personaSeFue != 0 && ahora - personaSeFue > AUSENCIA_PARA_BAILAR_MS) {
    Serial.println("[kaira] ¡has vuelto!");
    pedirBaile = true;
  }
  habiaPersona = hay;
}

bool relojEnHora() { return time(nullptr) > 1700000000; }   // posterior a nov. 2023

static bool tocaPastilla() {
  if (!relojEnHora()) return false;
  time_t ahora = time(nullptr);
  struct tm t;
  localtime_r(&ahora, &t);
  for (int i = 0; i < MAX_PASTILLAS; i++) {
    if (horario[i].activa && t.tm_hour == horario[i].hora && t.tm_min == horario[i].minuto &&
        ultimoDiaDada[i] != t.tm_yday) {
      ultimoDiaDada[i] = t.tm_yday;
      return true;
    }
  }
  return false;
}

static bool tocaPipi(uint32_t ahora) {
  if (!movilFuera || ahora - movilFueraDesde < MOVIL_FUERA_LIMITE_MS) return false;
  return !huboPipi || ahora - ultimoPipi > PIPI_ESPERA_MS;
}

static void seguirPersona() {
  int l, r;
  if (!seguirActivo || obstacleAhead() || !followCommand(l, r)) {
    drive(0, 0);
    return;
  }
  drive(l, r);
}

static void pasoDeBaile(uint32_t t) {
  switch ((t / 500) % 4) {
    case 0: drive(300, -300); tail(80); break;
    case 1: drive(-300, 300); tail(10); break;
    case 2: drive(0, 0);      tail(80); break;
    default: drive(0, 0);     tail(10); break;
  }
}

// ---------------------------------------------------------------------
void kairaBegin() {
  pinMode(PIN_CAMITA, INPUT_PULLUP);
  pinMode(PIN_BTN_PASTILLA, INPUT_PULLUP);
  pinMode(PIN_BTN_BAILAR, INPUT_PULLUP);
  setenv("TZ", KAIRA_TZ, 1);
  tzset();
  cambiar(Estado::Esperando);
  playSound(Sonido::Feliz);
}

void kairaUpdate() {
  if (pausa) return;
  uint32_t ahora = millis();
  leerBotones();
  actualizarCamita(ahora);
  actualizarPersona(ahora);

  switch (estado) {
    case Estado::Esperando:
      if (pedirPastilla || tocaPastilla()) {
        pedirPastilla = false;
        stopAll();
        playSound(Sonido::Pastilla);
        cambiar(Estado::Pastilla);
      } else if (tocaPipi(ahora)) {
        stopAll();
        playSound(Sonido::Enfado);
        cambiar(Estado::Enfadado);
      } else if (pedirBaile) {
        pedirBaile = false;
        playSound(Sonido::Baile);
        cambiar(Estado::Bailando);
      } else {
        seguirPersona();
      }
      break;

    case Estado::Pastilla:                    // primero la melodía, luego la pastilla
      if (!sonidoOcupado()) {
        dispensePill();
        playSound(Sonido::Feliz);
        cambiar(Estado::Esperando);
      }
      break;

    case Estado::Enfadado:                    // protesta moviendo la cola
      tail(((ahora - estadoDesde) / 200) % 2 ? 70 : 20);
      if (ahora - estadoDesde > ENFADO_MS) {
        tail(0);
        playSound(Sonido::Pipi);
        cambiar(Estado::Pipi);
      }
      break;

    case Estado::Pipi:                        // pee() bloquea: primero suena, luego se mea
      if (!sonidoOcupado()) {
        pee(PIPI_DURACION_MS);
        huboPipi = true;
        ultimoPipi = millis();
        cambiar(Estado::Esperando);
      }
      break;

    case Estado::Bailando:
      pasoDeBaile(ahora - estadoDesde);
      if (ahora - estadoDesde > DURACION_BAILE_MS) {
        stopAll();
        tail(0);
        cambiar(Estado::Esperando);
      }
      break;
  }
}

void kairaPedirPastilla() { pedirPastilla = true; }
void kairaPedirBaile()    { pedirBaile = true; }
void kairaSetSeguir(bool on) { seguirActivo = on; }

void kairaSetPausa(bool on) {
  pausa = on;
  if (on) stopAll();
  Serial.println(on ? "[kaira] PAUSA (modo manual)" : "[kaira] comportamiento activo");
}

void kairaSetHorario(int i, uint8_t hora, uint8_t minuto, bool activa) {
  if (i < 0 || i >= MAX_PASTILLAS) return;
  horario[i] = {hora, minuto, activa};
  ultimoDiaDada[i] = -1;
}

HoraPastilla kairaGetHorario(int i) {
  if (i < 0 || i >= MAX_PASTILLAS) return {0, 0, false};
  return horario[i];
}

const char* kairaEstado() { return nombre(estado); }

void kairaSimCamita(int modo) { simCamita = modo; }

void kairaImprimirEstado() {
  Serial.printf("estado=%s pausa=%d seguir=%d\n", nombre(estado), pausa, seguirActivo);
  Serial.printf("persona=%d ang=%.0f dist=%.2f\n", personPresent(), personAngle(), personDistance());
  if (movilFuera) Serial.printf("móvil fuera desde hace %lu s\n", (unsigned long)((millis() - movilFueraDesde) / 1000));
  else Serial.println("móvil en la camita");
  if (relojEnHora()) {
    time_t a = time(nullptr);
    struct tm t;
    localtime_r(&a, &t);
    Serial.printf("hora %02d:%02d\n", t.tm_hour, t.tm_min);
  } else {
    Serial.println("hora: sin poner (usa TIME)");
  }
  for (int i = 0; i < MAX_PASTILLAS; i++)
    if (horario[i].activa) Serial.printf("pastilla %d: %02d:%02d\n", i, horario[i].hora, horario[i].minuto);
}
