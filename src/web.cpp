// =====================================================================
// web.cpp — DUEÑO: D (se hace en F3). De momento no hace nada: el conejo
// funciona entero sin Wi-Fi.
//
// Plan F3:
//  1. Si hay SSID/clave guardados (Preferences), WiFi.begin(); si conecta,
//     configTzTime(KAIRA_TZ, "pool.ntp.org") para la hora.
//  2. Si no conecta en 10 s: WiFi.softAP("Kaira") (red propia).
//  3. WebServer en el puerto 80:
//       GET  /           página con estado, horarios y botones
//       POST /pastilla   -> kairaPedirPastilla()
//       POST /bailar     -> kairaPedirBaile()
//       POST /horario    -> kairaSetHorario(...) y guardar en Preferences
//       POST /hora       -> la página envía la hora del móvil (settimeofday)
//  4. webUpdate() solo llama a server.handleClient(): nunca bloquear.
// =====================================================================
#include "web.h"

void webBegin() {}
void webUpdate() {}
