import { View } from "react-native";
import { color } from "../tema";
import Conejo from "./Conejo";

// Iconos dibujados con Views para que se vean igual en iPhone y Android (sin emojis)

export function IconoConejo({ activo }) {
  return (
    <View style={{ height: 30, justifyContent: "center", opacity: activo ? 1 : 0.45 }}>
      <Conejo tam={22} cara={activo ? "feliz" : "atenta"} cuerpo={false} />
    </View>
  );
}

export function IconoPastilla({ activo }) {
  const c = activo ? color.acento : color.suave;
  return (
    <View style={{ height: 30, justifyContent: "center", opacity: activo ? 1 : 0.6 }}>
      <View style={{ width: 26, height: 12, borderRadius: 6, flexDirection: "row", overflow: "hidden", borderWidth: 2, borderColor: c, transform: [{ rotate: "-35deg" }] }}>
        <View style={{ flex: 1, backgroundColor: c }} />
        <View style={{ flex: 1, backgroundColor: "#fff" }} />
      </View>
    </View>
  );
}

// Rueda dentada simple para el botón de ajustes
export function IconoAjustes({ tam = 20, colorIcono = color.texto }) {
  const diente = { position: "absolute", width: tam * 0.22, height: tam, borderRadius: 2, backgroundColor: colorIcono, left: tam * 0.39 };
  return (
    <View style={{ width: tam, height: tam }}>
      {[0, 45, 90, 135].map((g) => (
        <View key={g} style={[diente, { transform: [{ rotate: `${g}deg` }] }]} />
      ))}
      <View style={{ position: "absolute", left: tam * 0.15, top: tam * 0.15, width: tam * 0.7, height: tam * 0.7, borderRadius: tam, backgroundColor: colorIcono }} />
      <View style={{ position: "absolute", left: tam * 0.34, top: tam * 0.34, width: tam * 0.32, height: tam * 0.32, borderRadius: tam, backgroundColor: color.tarjeta }} />
    </View>
  );
}
