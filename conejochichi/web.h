#pragma once
// =====================================================================
// web.h — D (F3). Wi-Fi opcional: el conejo funciona igual sin él.
//  - Con Wi-Fi de casa: se conecta, pone la hora por NTP y sirve la página.
//  - Sin Wi-Fi: crea su propia red "Kaira" y toma la hora del móvil.
// =====================================================================

void webBegin();
void webUpdate();                   // llamar en cada loop(), nunca bloquear
