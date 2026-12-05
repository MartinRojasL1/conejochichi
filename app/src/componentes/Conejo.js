import { useEffect, useRef } from "react";
import { Animated, Easing, StyleSheet, Text, View } from "react-native";
import { color } from "../tema";

// Cara de Kaira dibujada con Views (se ve igual en todos los móviles, sin emojis).
// cara: "dormida" | "atenta" | "feliz" | "guino" | "enfadada" | "apagada"
// deco: texto pequeño arriba a la derecha (z z, ♪, 💊, 💦...)
export default function Conejo({ tam = 150, cara = "atenta", deco = null, botar = false }) {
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

  const orejas = {
    dormida: [-32, 32],
    apagada: [-38, 38],
    enfadada: [-55, 55],
    atenta: [-8, 8],
    feliz: [-14, 14],
    guino: [-14, 22],
  }[cara] ?? [-10, 10];

  const tinta = cara === "apagada" ? color.apagado : color.texto;
  const mejillas = cara === "feliz" || cara === "guino";
  const cabeza = { w: 120 * k, h: 104 * k };

  return (
    <Animated.View style={{ width: tam, height: tam * 1.1, transform: [{ translateY: mover }] }}>
      {/* Orejas */}
      {[0, 1].map((i) => (
        <View
          key={i}
          style={[
            estilos.oreja,
            {
              width: 30 * k,
              height: 74 * k,
              borderRadius: 15 * k,
              left: (i === 0 ? 37 : 83) * k,
              top: 6 * k,
              transform: [{ translateY: 30 * k }, { rotate: `${orejas[i]}deg` }, { translateY: -30 * k }],
            },
          ]}
        >
          <View style={[estilos.orejaDentro, { width: 14 * k, height: 50 * k, borderRadius: 7 * k, marginTop: 10 * k }]} />
        </View>
      ))}

      {/* Cabeza */}
      <View
        style={[
          estilos.cabeza,
          { width: cabeza.w, height: cabeza.h, borderRadius: cabeza.h / 2, left: 15 * k, top: 56 * k, borderWidth: 2 * k },
        ]}
      >
        {/* Mejillas */}
        {mejillas
          ? [0.2, 0.8].map((x) => (
              <View
                key={x}
                style={[estilos.mejilla, { width: 20 * k, height: 11 * k, borderRadius: 6 * k, left: cabeza.w * x - 10 * k, top: cabeza.h * 0.58 }]}
              />
            ))
          : null}

        {/* Ojos */}
        {[0, 1].map((i) => (
          <Ojo
            key={i}
            k={k}
            tipo={cara === "guino" ? (i === 0 ? "feliz" : "abierto") : TIPO_OJO[cara]}
            tinta={tinta}
            izquierdo={i === 0}
            x={cabeza.w * (i === 0 ? 0.32 : 0.68)}
            y={cabeza.h * 0.42}
          />
        ))}

        {/* Nariz y boca */}
        <View style={[estilos.nariz, { width: 10 * k, height: 7 * k, borderRadius: 4 * k, left: cabeza.w / 2 - 5 * k, top: cabeza.h * 0.58 }]} />
        {[-1, 1].map((lado) => (
          <View
            key={lado}
            style={{
              position: "absolute",
              width: 10 * k,
              height: 6 * k,
              left: cabeza.w / 2 + (lado < 0 ? -10 * k : 0),
              top: cabeza.h * 0.62,
              borderColor: tinta,
              borderBottomWidth: 2 * k,
              borderLeftWidth: lado < 0 ? 0 : 2 * k,
              borderRightWidth: lado < 0 ? 2 * k : 0,
              borderBottomLeftRadius: 6 * k,
              borderBottomRightRadius: 6 * k,
            }}
          />
        ))}
      </View>

      {deco ? <Text style={[estilos.deco, { fontSize: 22 * k, right: -14 * k, top: 18 * k }]}>{deco}</Text> : null}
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
    return <View style={{ position: "absolute", left: x - 7 * k, top: y, width: 14 * k, height: 3 * k, borderRadius: 2 * k, backgroundColor: tinta }} />;
  }
  if (tipo === "feliz") {
    // forma ∩ (ojos sonrientes ^ ^)
    return (
      <View
        style={{
          position: "absolute", left: x - 7 * k, top: y - 4 * k, width: 14 * k, height: 8 * k,
          borderColor: tinta, borderTopWidth: 3 * k, borderLeftWidth: 3 * k, borderRightWidth: 3 * k,
          borderTopLeftRadius: 8 * k, borderTopRightRadius: 8 * k,
        }}
      />
    );
  }
  return (
    <>
      {tipo === "enfadado" ? (
        <View
          style={{
            position: "absolute", left: x - 9 * k, top: y - 12 * k, width: 18 * k, height: 3 * k, borderRadius: 2 * k,
            backgroundColor: tinta, transform: [{ rotate: izquierdo ? "20deg" : "-20deg" }],
          }}
        />
      ) : null}
      <View style={{ position: "absolute", left: x - 5 * k, top: y - 6 * k, width: 10 * k, height: 13 * k, borderRadius: 5 * k, backgroundColor: tinta }}>
        <View style={{ width: 3.5 * k, height: 3.5 * k, borderRadius: 2 * k, backgroundColor: "#fff", marginLeft: 2 * k, marginTop: 2.5 * k }} />
      </View>
    </>
  );
}

const estilos = StyleSheet.create({
  oreja: { position: "absolute", backgroundColor: "#fff", borderWidth: 2, borderColor: color.borde, alignItems: "center" },
  orejaDentro: { backgroundColor: color.rosa },
  cabeza: { position: "absolute", backgroundColor: "#fff", borderColor: color.borde },
  mejilla: { position: "absolute", backgroundColor: color.rosa, opacity: 0.55 },
  nariz: { position: "absolute", backgroundColor: color.acento },
  deco: { position: "absolute", color: color.acento, fontWeight: "800" },
});
