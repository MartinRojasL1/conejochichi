// =====================================================================
// seguir.cpp — DUEÑO: C.  Ahora es una versión SIMULADA: la persona se
// "inventa" desde la consola (PERSON <ángulo> <distancia> / NOPERSON).
// C sustituye lidarUpdate() y las funciones por las reales sin cambiar seguir.h.
// =====================================================================
#include "seguir.h"
#include "config.h"

static bool  hay = false;
static float angulo = 0, distancia = 0;

void seguirBegin() {
  // TODO(C): Serial2.begin(LIDAR_BAUD, SERIAL_8N1, PIN_LIDAR_RX, PIN_LIDAR_TX);
  // TODO(C): arrancar el escaneo del RPLIDAR C1.
  Serial.println("[seguir] SIMULADO: usa PERSON / NOPERSON en la consola");
}

void lidarUpdate() {
  // TODO(C): leer puntos sin bloquear, agrupar en objetos, detectar piernas,
  //          fijar el objetivo y actualizar hay / angulo / distancia.
}

bool  personPresent()  { return hay; }
float personAngle()    { return angulo; }
float personDistance() { return distancia; }

bool followCommand(int &left, int &right) {
  if (!hay) { left = right = 0; return false; }
  // Controlador proporcional sencillo (C lo afina con el robot real)
  float giro   = constrain(angulo * 8.0f, (float)-VELOCIDAD_MAX, (float)VELOCIDAD_MAX);
  float avance = constrain((distancia - 0.5f) * 600.0f, 0.0f, (float)VELOCIDAD_MAX);
  left  = (int)(avance - giro);   // ángulo positivo = izquierda -> rueda derecha más rápida
  right = (int)(avance + giro);
  return true;
}

bool obstacleAhead() {
  return hay && distancia < 0.2f && fabsf(angulo) < 30;   // TODO(C): con el lidar, cualquier objeto
}

void simPerson(bool present, float angleDeg, float distM) {
  hay = present;
  angulo = angleDeg;
  distancia = distM;
}
