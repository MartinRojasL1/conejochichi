#pragma once
// =====================================================================
// sonido.h — D. Melodías con tonos, sin bloquear el resto del programa.
// =====================================================================

enum class Sonido { Feliz, Pastilla, Enfado, Pipi, Baile };

void sonidoBegin();
void sonidoUpdate();                // llamar en cada loop()
void playSound(Sonido s);           // empieza la melodía (corta la anterior)
bool sonidoOcupado();               // true mientras suena algo
