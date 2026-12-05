"""kaira_base.py — base de prueba de Kaira (CadQuery). Todo se imprime SIN soportes.

Piezas (carpeta salida/):
  base.stl             plataforma con el hueco para 2 STS3215 espalda con espalda. Ya viene BOCA ABAJO:
                       la cara de arriba de la plataforma sobre la cama, las paredes del hueco hacia arriba.
  soporte_camara.stl   soporte de la cámara 32x32 (inclinado hacia arriba).
  separador_pi.stl     separador de la Raspberry Pi 5. Imprimir 4.
  patin_Dxx.stl        apoyo delantero para ruedas de xx mm de diámetro. Imprimir solo el que toque.

Tornillería: 4 x M2.5 x 12 + tuercas (Pi) · 4 x M3 x 10 (soporte cámara 2 + patín 2) · 4 x M2 x 6 (cámara)
             · 4 bridas (servos)

Ejes del robot: X hacia delante, Y hacia la izquierda, Z hacia arriba. Medidas en mm.
Medidas del servo sacadas del modelo oficial STEP del SO-ARM100 (STS3215_03a.step).
"""
import os

import cadquery as cq

# ---------------------------------------------------------------- parámetros
HOLGURA = 0.3            # juego entre el servo y su hueco (súbelo a 0.4 si entra muy justo)
PARED = 3.0              # grosor de paredes y plataforma

# Servo STS3215 (modelo oficial)
SERVO_L = 45.4           # largo (de delante a atrás)
SERVO_A = 24.8           # ancho (en vertical)
SERVO_G = 31.8           # grosor entre la cara del eje y la cara trasera (hacia los lados)
EJE_X = 12.5             # el eje está a 12.5 mm del centro del servo, hacia atrás
HUECO_CENTRAL = 16.0     # espacio entre las caras traseras: enchufes de los cables + disco trasero

# Raspberry Pi 5: placa 85 x 56; agujeros a 3.5 mm de los bordes (58 x 49 entre centros)
PI_X0 = 30.0             # dónde empieza la placa (X); por delante de los servos para poder poner tuercas
PI_SEPARADOR = 6.0       # alto de los separadores

# Cámara WowRobo: placa 32 x 32, 4 agujeros M2 a 27.2 mm entre centros
CAM_AGUJEROS = 27.2
CAM_ALTO = 45.0          # altura del centro de la cámara sobre la plataforma
CAM_INCLINACION = 12.0   # grados hacia arriba (para ver a una persona de pie)

DIAMETROS_RUEDA = [50, 55, 60, 65, 70, 75, 80]

# ---------------------------------------------------------------- medidas derivadas
ANCHO = 2 * (SERVO_G + HOLGURA) + HUECO_CENTRAL       # ancho total (Y)
ALTO_HUECO = SERVO_A + HOLGURA                          # alto del hueco del servo (Z)
X_PARED_TRAS = -SERVO_L / 2 - HOLGURA - PARED
X_PARED_DEL = SERVO_L / 2 + HOLGURA
X_TRAS = X_PARED_TRAS - 7                               # deja sitio a las ranuras de las bridas
CAM_X = PI_X0 + 85 + 6                                   # pie del soporte de la cámara
PATIN_X = CAM_X + 5                                      # patín justo debajo de la cámara (lleva el peso)
X_DEL = PATIN_X + 12
PI_AGUJEROS = [(PI_X0 + dx, dy) for dx in (3.5, 61.5) for dy in (-24.5, 24.5)]
CAM_PIE_AGUJEROS = [(CAM_X + 4, dy) for dy in (-13, 13)]
PATIN_AGUJEROS = [(PATIN_X + 4, dy) for dy in (-6, 6)]


def caja(lx, ly, lz, x, y, z):
    """Caja con la esquina mínima en (x, y, z)."""
    return cq.Workplane("XY").box(lx, ly, lz, centered=False).translate((x, y, z))


def base():
    # Plataforma: cara de abajo en Z=0 (= parte de arriba de los servos)
    p = caja(X_DEL - X_TRAS, ANCHO, PARED, X_TRAS, -ANCHO / 2, 0)
    # Paredes delante y detrás de los servos
    for x in (X_PARED_TRAS, X_PARED_DEL):
        p = p.union(caja(PARED, ANCHO, ALTO_HUECO, x, -ANCHO / 2, -ALTO_HUECO))
    # Topes para que los servos no se deslicen hacia el centro (solo delante: detrás está el disco trasero)
    for lado in (1, -1):
        y0 = HUECO_CENTRAL / 2 - 3 if lado > 0 else -HUECO_CENTRAL / 2
        p = p.union(caja(3, 3, ALTO_HUECO, X_PARED_DEL - 3, y0, -ALTO_HUECO))
    # Ranuras para bridas: una delante y una detrás de cada servo
    for lado in (1, -1):
        y = lado * (HUECO_CENTRAL / 2 + SERVO_G / 2)
        for x in (X_PARED_TRAS - 4.5, X_PARED_DEL + PARED + 1):
            p = p.cut(caja(3.5, 6, 20, x, y - 3, -5))
    # Paso de los cables de los servos hacia arriba (centro)
    p = p.cut(caja(24, HUECO_CENTRAL - 2, 20, -13.6, -(HUECO_CENTRAL - 2) / 2, -5))
    # Agujeros: Pi (M2.5), pie de la cámara (M3), patín (M3)
    for (x, y), d in ([(a, 2.9) for a in PI_AGUJEROS] + [(a, 3.4) for a in CAM_PIE_AGUJEROS]
                      + [(a, 3.4) for a in PATIN_AGUJEROS]):
        p = p.cut(cq.Workplane("XY").circle(d / 2).extrude(20).translate((x, y, -5)))
    # Aligerado bajo la Pi
    p = p.cut(cq.Workplane("XY").box(36, ANCHO - 26, 20).edges("|Z").fillet(5).translate((PI_X0 + 32.5, 0, 0)))
    return p


def soporte_camara():
    """Pie (sobre la plataforma) + placa para la cámara, inclinada CAM_INCLINACION hacia arriba."""
    lado = CAM_AGUJEROS + 10
    pie = caja(16, lado, PARED, 0, -lado / 2, 0)
    for _, dy in CAM_PIE_AGUJEROS:
        pie = pie.cut(cq.Workplane("XY").circle(1.7).extrude(10).translate((4, dy, -1)))
    # Placa en el plano YZ, cara delantera hacia +X, centrada en Z=0 (luego se sube a CAM_ALTO)
    placa = (cq.Workplane("YZ").rect(lado, lado).extrude(PARED)
             .faces(">X").workplane().rect(15, 15).cutThruAll())            # hueco para lo de detrás de la placa
    tetones = (cq.Workplane("YZ").workplane(offset=PARED)
               .rect(CAM_AGUJEROS, CAM_AGUJEROS, forConstruction=True).vertices().circle(2.6).extrude(4))
    placa = placa.union(tetones)
    for sy in (-1, 1):
        for sz in (-1, 1):
            placa = placa.cut(cq.Workplane("YZ").circle(0.9).extrude(20)
                              .translate((-5, sy * CAM_AGUJEROS / 2, sz * CAM_AGUJEROS / 2)))   # M2 rosca en plástico
    col_alto = CAM_ALTO - lado / 2 + 2
    columna = caja(PARED, lado, col_alto, 0, -lado / 2, -lado / 2 - col_alto + 1)
    placa = placa.union(columna).translate((0, 0, CAM_ALTO))
    placa = placa.rotate((0, 0, 0), (0, 1, 0), -CAM_INCLINACION)      # la parte de arriba se va hacia atrás
    placa = placa.translate((10, 0, PARED - 0.5))
    pieza = pie.union(placa)
    # Escuadras traseras
    for y in (-lado / 2, lado / 2 - 3):
        escuadra = (cq.Workplane("XZ").polyline([(0, 0), (-10, 0), (0, 22)]).close().extrude(-3)
                    .translate((10.5, y, PARED - 0.5)))
        pieza = pieza.union(escuadra)
    return pieza.cut(caja(200, 200, 50, -100, -100, -50))               # nada por debajo de la plataforma


def separador_pi():
    return cq.Workplane("XY").circle(3.2).circle(1.45).extrude(PI_SEPARADOR)


def patin(diametro_rueda):
    """Columna con punta redondeada, de la plataforma al suelo, para ruedas de ese diámetro."""
    altura = diametro_rueda / 2 + ALTO_HUECO / 2          # eje = radio; plataforma a medio hueco por encima del eje
    r = 7.0
    columna = cq.Workplane("XY").rect(16, 22).extrude(altura - r).edges("|Z").fillet(3)
    punta = cq.Workplane("XY").sphere(r).translate((0, 0, altura - r))
    pieza = columna.union(punta).intersect(cq.Workplane("XY").box(16, 22, altura, centered=(True, True, False)))
    for dy in (-6, 6):
        pieza = pieza.cut(cq.Workplane("XY").circle(1.35).extrude(12).translate((0, dy, -0.1)))   # M3 rosca en plástico
    return pieza


if __name__ == "__main__":
    os.makedirs("salida", exist_ok=True)
    exportar = lambda pieza, nombre: cq.exporters.export(pieza, f"salida/{nombre}", tolerance=0.05, angularTolerance=0.1)
    b = base()
    exportar(b.rotate((0, 0, 0), (1, 0, 0), 180), "base.stl")        # boca abajo, lista para imprimir
    cq.exporters.export(b, "salida/base.step")
    exportar(soporte_camara(), "soporte_camara.stl")
    exportar(separador_pi(), "separador_pi.stl")
    for d in DIAMETROS_RUEDA:
        exportar(patin(d), f"patin_D{d}.stl")
    bb = b.val().BoundingBox()
    print(f"base: {bb.xlen:.1f} x {bb.ylen:.1f} x {bb.zlen:.1f} mm")
