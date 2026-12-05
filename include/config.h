#pragma once
#include <Arduino.h>

// =====================================================================
// config.h — pines, IDs y tiempos. Un único sitio para todos los números.
// Pines PROVISIONALES: B y C los confirman en F1 y avisan en el check-in.
// =====================================================================

// ---- Bus de servos (driver Waveshare) -> Serial1 -------------------- (B)
const int  PIN_SERVO_RX = D0;
const int  PIN_SERVO_TX = D1;
const long SERVO_BAUD   = 1000000;

// ---- Lidar RPLIDAR C1 -> Serial2 ------------------------------------ (C)
const int  PIN_LIDAR_RX = D5;   // llega del TX del lidar
const int  PIN_LIDAR_TX = D6;   // va al RX del lidar
const long LIDAR_BAUD   = 460800;

// ---- Entradas: pulsador a GND, se leen con INPUT_PULLUP ------------- (D)
const int PIN_CAMITA       = D7;   // apretado (LOW) = móvil en la camita
const int PIN_BTN_PASTILLA = D8;   // "pastilla ahora"
const int PIN_BTN_BAILAR   = D9;   // "bailar"
// Mientras la camita no esté montada, se considera que el móvil está dentro
// (si no, el pin al aire diría "fuera" y el conejo se mearía cada minuto).
const bool CAMITA_CONECTADA = false;

// ---- Audio: tono -> filtro RC -> jack de los altavoces --------------- (D)
const int PIN_ALTAVOZ = D10;

// ---- IDs de los servos ----------------------------------------------- (B)
const uint8_t ID_RUEDA_IZQ = 1;
const uint8_t ID_RUEDA_DER = 2;
const uint8_t ID_COLA      = 3;
const uint8_t ID_PASTILLAS = 4;
const uint8_t ID_PIPI      = 5;

// ---- Movimiento --------------------------------------------------------
const int      VELOCIDAD_MAX    = 400;   // de 1000; bajo para casa (escaleras, mascotas)
const uint32_t DRIVE_TIMEOUT_MS = 500;   // sin drive() en este tiempo -> ruedas paradas

// ---- Comportamiento (D) ----------------------------------------------
const uint32_t MOVIL_FUERA_LIMITE_MS   = 30UL * 1000;  // demo: 30 s · en casa: 30 min
const uint32_t PIPI_ESPERA_MS          = 60UL * 1000;  // mínimo entre dos pipís
const uint32_t PIPI_DURACION_MS        = 1500;
const uint32_t AUSENCIA_PARA_BAILAR_MS = 60UL * 1000;  // vuelves tras 1 min fuera -> baila
const uint32_t DURACION_BAILE_MS       = 6000;
const uint32_t ENFADO_MS               = 2000;         // protesta antes de mearse

// Zona horaria para el horario de pastillas (Europa central, con horario de verano)
#define KAIRA_TZ "CET-1CEST,M3.5.0,M10.5.0/3"
