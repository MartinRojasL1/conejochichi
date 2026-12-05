#pragma once
// =====================================================================
// seguir.h — CONTRATO de C (Lidar y seguimiento).
// Convención de ángulos: 0 = delante, positivo = a la IZQUIERDA del conejo, en grados.
// =====================================================================

void seguirBegin();
void lidarUpdate();                 // leer el lidar; llamar en cada loop(), nunca bloquear

bool  personPresent();              // ¿hay alguien (piernas) entre 0,4 y 2,5 m?
float personAngle();                // grados, ver convención arriba
float personDistance();             // metros

// Velocidades sugeridas para seguir a la persona. false si no hay objetivo (l = r = 0).
// Solo SUGIERE: quien llama a drive() es kaira.cpp.
bool followCommand(int &left, int &right);

bool obstacleAhead();               // true si hay algo a menos de 20 cm delante

// --- Solo para pruebas sin lidar (consola: PERSON / NOPERSON) ---
void simPerson(bool present, float angleDeg, float distM);
