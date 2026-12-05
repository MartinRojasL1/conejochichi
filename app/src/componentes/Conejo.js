import { useEffect, useRef } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import { color } from "../tema";

// Kaira dibujada con Views, como el modelo 3D: orejas largas ovaladas, ojos azules,
// nariz rosa, mofletes redondos y cuerpo con patitas. Se ve igual en todos los móviles.
// cara: "dormida" | "atenta" | "feliz" | "guino" | "enfadada" | "apagada"
// deco: texto pequeño arriba a la derecha (z z, ♪, 💊, 💦...)
// cuerpo: false para dibujar solo la cabeza (iconos pequeños)
const PIEL = "#f5f2ec";
const LINEA = "#d9d2c5";
const OJO = "#1f4fa3";
const NARIZ = "#e8879a";

export default function Conejo({ tam = 150, cara = "atenta", deco = null, botar = false, cuerpo = true }) {
  const k = tam / 150;
  const anim = useRef(new Animated.Value(0)).current;

  useEffect(() => {
    // Respira despacio siempre; bota más rápido si está bailando o siguiendo
    const bucle = Animated.loop(
      Animated.sequence([
        Animated.timing(anim, { toValue: 1, duration: botar ? 350 : 1800, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
        Animated.timing(anim, { toValue: 0, duration: botar ? 350 : 1800, easing: Easing.inOut(Easing.quad), useNativeDriver: true }),
      ])
    );
    bucle.start();
    return () => bucle.stop();
  }, [botar, anim]);

  const mover = anim.interpolate({ inputRange: [0, 1], outputRange: [0, botar ? -8 * k : -2 * k] });

  // Inclinación de cada oreja según el ánimo (como en el modelo: abiertas hacia fuera)
  const orejas = {
    dormida: [-48, 48],
    apagada: [-55, 55],
    enfadada: [-58, 58],
    atenta: [-24, 24],
    feliz: [-30, 30],
    guino: [-30, 40],
  }[cara] ?? [-26, 26];

  const apagada = cara === "apagada";
  const colorOjo = apagada ? color.apagado : OJO;
  const mejillas = cara === "feliz" || cara === "guino";

  // Medidas (todo escala con k)
  const cab = { w: 112 * k, h: 102 * k, x: 19 * k, y: 58 * k };
  const alto = cuerpo ? 230 * k : 162 * k;

  return (
    <Animated.View style={{ width: tam, height: alto, transform: [{ translateY: mover }], opacity: apagada ? 0.75 : 1 }}>
      {/* Cuerpo (detrás de la cabeza) */}
      {cuerpo ? (
        <>
          <View style={[estilos.pieza, { width: 124 * k, height: 92 * k, borderRadius: 62 * k, left: 13 * k, top: 138 * k, borderWidth: 1.5 * k }]} />
          {/* Patitas de delante */}
          {[0, 1].map((i) => (
            <View key={`b${i}`} style={[estilos.pieza, { width: 28 * k, height: 28 * k, borderRadius: 14 * k, left: (i === 0 ? 14 : 108) * k, top: 160 * k, borderWidth: 1.5 * k }]} />
          ))}
          {/* Pies */}
          {[0, 1].map((i) => (
            <View key={`p${i}`} style={[estilos.pieza, { width: 34 * k, height: 26 * k, borderRadius: 17 * k, left: (i === 0 ? 34 : 82) * k, top: 206 * k, borderWidth: 1.5 * k }]} />
          ))}
        </>
      ) : null}

      {/* Orejas: óvalos largos inclinados hacia fuera */}
      {[0, 1].map((i) => (
        <View
          key={i}
          style={[
            estilos.pieza,
            {
              width: 40 * k,
              height: 86 * k,
              borderRadius: 20 * k,
              borderWidth: 1.5 * k,
              left: (i === 0 ? 34 : 76) * k,
              top: 6 * k,
              alignItems: "center",
              transform: [{ translateY: 40 * k }, { rotate: `${orejas[i]}deg` }, { translateY: -40 * k }],
            },
          ]}
        >
          <View style={{ width: 1.2 * k, height: 40 * k, marginTop: 28 * k, backgroundColor: LINEA }} />
        </View>
      ))}

      {/* Cabeza */}
      <View style={[estilos.pieza, { width: cab.w, height: cab.h, borderRadius: cab.h / 2, left: cab.x, top: cab.y, borderWidth: 1.5 * k }]}>
        {/* Brillo */}
        <View style={{ position: "absolute", width: 8 * k, height: 5 * k, borderRadius: 4 * k, backgroundColor: "#fff", left: cab.w * 0.5 - 4 * k, top: cab.h * 0.2 }} />

        {/* Mejillas rosas */}
        {mejillas
          ? [0.15, 0.85].map((x) => (
              <View key={x} style={{ position: "absolute", width: 18 * k, height: 10 * k, borderRadius: 6 * k, backgroundColor: color.rosa, opacity: 0.6, left: cab.w * x - 9 * k, top: cab.h * 0.6 }} />
            ))
          : null}

        {/* Ojos */}
        {[0, 1].map((i) => (
          <Ojo
            key={i}
            k={k}
            tipo={cara === "guino" ? (i === 0 ? "feliz" : "abierto") : TIPO_OJO[cara]}
            tinta={colorOjo}
            izquierdo={i === 0}
            x={cab.w * (i === 0 ? 0.3 : 0.7)}
            y={cab.h * 0.42}
          />
        ))}

        {/* Mofletes (los dos círculos de la boca) */}
        {[-1, 1].map((lado) => (
          <View
            key={lado}
            style={[
              estilos.pieza,
              { width: 26 * k, height: 24 * k, borderRadius: 13 * k, borderWidth: 1.2 * k, left: cab.w / 2 - 13 * k + lado * 11.5 * k, top: cab.h * 0.6 },
            ]}
          />
        ))}
        {/* Nariz */}
        <View style={{ position: "absolute", width: 15 * k, height: 10 * k, borderRadius: 6 * k, backgroundColor: NARIZ, left: cab.w / 2 - 7.5 * k, top: cab.h * 0.56 }} />
      </View>

      {deco ? <Text style={[estilos.deco, { fontSize: 22 * k, right: -10 * k, top: 30 * k }]}>{deco}</Text> : null}
    </Animated.View>
  );
}

const TIPO_OJO = {
  dormida: "cerrado",
  apagada: "cerrado",
  atenta: "abierto",
  feliz: "feliz",
  enfadada: "enfadado",
};

function Ojo({ k, tipo, tinta, x, y, izquierdo }) {
  if (tipo === "cerrado") {
    return <View style={{ position: "absolute", left: x - 8 * k, top: y + 2 * k, width: 16 * k, height: 3.5 * k, borderRadius: 2 * k, backgroundColor: tinta }} />;
  }
  if (tipo === "feliz") {
    // forma ∩ (ojos sonrientes ^ ^)
    return (
      <View
        style={{
          position: "absolute", left: x - 8 * k, top: y - 3 * k, width: 16 * k, height: 9 * k,
          borderColor: tinta, borderTopWidth: 3.5 * k, borderLeftWidth: 3.5 * k, borderRightWidth: 3.5 * k,
          borderTopLeftRadius: 9 * k, borderTopRightRadius: 9 * k,
        }}
      />
    );
  }
  return (
    <>
      {tipo === "enfadado" ? (
        <View
          style={{
            position: "absolute", left: x - 10 * k, top: y - 16 * k, width: 20 * k, height: 3.5 * k, borderRadius: 2 * k,
            backgroundColor: color.texto, transform: [{ rotate: izquierdo ? "22deg" : "-22deg" }],
          }}
        />
      ) : null}
      {/* Ojo azul ovalado con brillo, como el modelo */}
      <View style={{ position: "absolute", left: x - 7 * k, top: y - 10 * k, width: 14 * k, height: 20 * k, borderRadius: 7 * k, backgroundColor: tinta }}>
        <View style={{ width: 4.5 * k, height: 6 * k, borderRadius: 3 * k, backgroundColor: "#fff", marginLeft: 2.5 * k, marginTop: 3 * k, opacity: 0.9 }} />
      </View>
    </>
  );
}

const estilos = StyleSheet.create({
  pieza: { position: "absolute", backgroundColor: PIEL, borderColor: LINEA },
  deco: { position: "absolute", color: color.acento, fontWeight: "800" },
});
