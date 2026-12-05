// =====================================================================
// consola.cpp — DUEÑO: D.  Comandos por el monitor serie para probar cada
// parte por separado. Escribe HELP.
// =====================================================================
#include "consola.h"
#include "config.h"
#include "kaira.h"
#include "motores.h"
#include "seguir.h"
#include "sonido.h"
#include <sys/time.h>
#include <time.h>

static char linea[64];
static uint8_t largo = 0;

// En modo MANUAL la consola repite el último DRIVE (drive() para solo a los 500 ms)
static bool manual = false;
static bool manualDrive = false;
static int manualL = 0, manualR = 0;

static void ayuda() {
  Serial.println(
      "--- Kaira: comandos ---\n"
      "MANUAL / AUTO        pausar / reanudar el comportamiento\n"
      "DRIVE l r | STOP     ruedas (-1000..1000), solo en MANUAL\n"
      "TAIL g | WIGGLE n    cola (0..90) / mover la cola n veces\n"
      "PILL | PEE ms        probar dispensador / jeringa\n"
      "PERSON ang dist      simular persona (grados, +izq; metros)\n"
      "NOPERSON             simular que no hay nadie\n"
      "PHONE OUT|IN|REAL    simular la camita del móvil\n"
      "PILLNOW | DANCE      pedir pastilla / baile a Kaira\n"
      "FOLLOW ON|OFF        activar / desactivar el seguimiento\n"
      "SOUND n              0 feliz, 1 pastilla, 2 enfado, 3 pipí, 4 baile\n"
      "TIME aaaa-mm-dd hh:mm  poner la hora\n"
      "SCHED i hh:mm | SCHED i OFF  horario de pastillas (i = 0..3)\n"
      "STATE | PING | HELP");
}

static void ponerHora(int a, int mes, int d, int h, int m) {
  struct tm t = {};
  t.tm_year = a - 1900;
  t.tm_mon = mes - 1;
  t.tm_mday = d;
  t.tm_hour = h;
  t.tm_min = m;
  t.tm_isdst = -1;
  struct timeval tv = {mktime(&t), 0};
  settimeofday(&tv, nullptr);
}

static void ejecutar(char* c) {
  int a, b, d, h, m;
  float fa, fb;
  char palabra[8];

  if (!strcmp(c, "HELP")) ayuda();
  else if (!strcmp(c, "PING")) Serial.println("PONG");
  else if (!strcmp(c, "STATE")) kairaImprimirEstado();
  else if (!strcmp(c, "MANUAL")) { manual = true; kairaSetPausa(true); }
  else if (!strcmp(c, "AUTO")) { manual = manualDrive = false; kairaSetPausa(false); }
  else if (sscanf(c, "DRIVE %d %d", &a, &b) == 2) {
    if (!manual) Serial.println("Primero MANUAL (si no, Kaira controla las ruedas)");
    else { manualDrive = true; manualL = a; manualR = b; }
  }
  else if (!strcmp(c, "STOP")) { manualDrive = false; stopAll(); }
  else if (sscanf(c, "TAIL %d", &a) == 1) tail(a);
  else if (sscanf(c, "WIGGLE %d", &a) == 1) wiggle(a);
  else if (!strcmp(c, "PILL")) dispensePill();
  else if (sscanf(c, "PEE %d", &a) == 1) pee(a);
  else if (sscanf(c, "PERSON %f %f", &fa, &fb) == 2) simPerson(true, fa, fb);
  else if (!strcmp(c, "NOPERSON")) simPerson(false, 0, 0);
  else if (!strcmp(c, "PHONE OUT")) kairaSimCamita(0);
  else if (!strcmp(c, "PHONE IN")) kairaSimCamita(1);
  else if (!strcmp(c, "PHONE REAL")) kairaSimCamita(-1);
  else if (!strcmp(c, "PILLNOW")) kairaPedirPastilla();
  else if (!strcmp(c, "DANCE")) kairaPedirBaile();
  else if (!strcmp(c, "FOLLOW ON")) kairaSetSeguir(true);
  else if (!strcmp(c, "FOLLOW OFF")) kairaSetSeguir(false);
  else if (sscanf(c, "SOUND %d", &a) == 1 && a >= 0 && a <= 4) playSound((Sonido)a);
  else if (sscanf(c, "TIME %d-%d-%d %d:%d", &a, &b, &d, &h, &m) == 5) ponerHora(a, b, d, h, m);
  else if (sscanf(c, "SCHED %d %d:%d", &a, &h, &m) == 3) kairaSetHorario(a, h, m, true);
  else if (sscanf(c, "SCHED %d %7s", &a, palabra) == 2 && !strcmp(palabra, "OFF")) kairaSetHorario(a, 0, 0, false);
  else { Serial.printf("? '%s' — escribe HELP\n", c); return; }
  Serial.println("OK");
}

void consolaUpdate() {
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch == '\r') continue;
    if (ch == '\n') {
      linea[largo] = 0;
      for (uint8_t i = 0; i < largo; i++) linea[i] = toupper(linea[i]);
      if (largo) ejecutar(linea);
      largo = 0;
    } else if (largo < sizeof(linea) - 1) {
      linea[largo++] = ch;
    }
  }
  if (manual && manualDrive) drive(manualL, manualR);
}
