#pragma once
#include <Arduino.h>
// =====================================================================
// kaira.h — D. Comportamiento: la máquina de estados del conejo.
// Es el ÚNICO módulo que decide cuándo moverse (el único que llama a drive()).
// =====================================================================

const int MAX_PASTILLAS = 4;
struct HoraPastilla { uint8_t hora; uint8_t minuto; bool activa; };

void kairaBegin();
void kairaUpdate();                 // llamar en cada loop()

// Peticiones (botones, consola o página web)
void kairaPedirPastilla();
void kairaPedirBaile();
void kairaSetSeguir(bool on);       // activar/desactivar el seguimiento
void kairaSetPausa(bool on);        // pausa total (modo MANUAL de la consola)

// Horario de pastillas
void kairaSetHorario(int i, uint8_t hora, uint8_t minuto, bool activa);
HoraPastilla kairaGetHorario(int i);
bool relojEnHora();                 // false hasta que NTP o la página web ponen la hora

// Estado, para la consola y la página web
const char* kairaEstado();
void kairaImprimirEstado();

// Solo pruebas: -1 = pulsador real, 0 = móvil fuera, 1 = móvil en la camita
void kairaSimCamita(int modo);
