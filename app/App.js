import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import * as api from "./src/api";
import { pedirPermiso } from "./src/notificaciones";
import Inicio from "./src/pantallas/Inicio";
import Pastillas from "./src/pantallas/Pastillas";
import { color } from "./src/tema";

const PESTANAS = [
  { id: "inicio", icono: "🐰", texto: "Inicio" },
  { id: "pastillas", icono: "💊", texto: "Pastillas" },
];

export default function App() {
  const [pestana, setPestana] = useState("inicio");
  const [ip, setIp] = useState(api.getIp());

  useEffect(() => {
    pedirPermiso().catch(() => {});
  }, []);

  function cambiarIp(nueva) {
    api.setIp(nueva);
    setIp(api.getIp());
  }

  return (
    <View style={estilos.app}>
      <StatusBar style="dark" />
      <View style={estilos.pantalla}>
        {pestana === "inicio" ? <Inicio ip={ip} onCambiarIp={cambiarIp} /> : <Pastillas ip={ip} />}
      </View>

      <View style={estilos.barra}>
        {PESTANAS.map((p) => {
          const activa = p.id === pestana;
          return (
            <Pressable key={p.id} style={estilos.pestana} onPress={() => setPestana(p.id)}>
              <Text style={[estilos.icono, !activa && { opacity: 0.4 }]}>{p.icono}</Text>
              <Text style={[estilos.textoPestana, activa && { color: color.acento, fontWeight: "700" }]}>
                {p.texto}
              </Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

const estilos = StyleSheet.create({
  app: { flex: 1, backgroundColor: color.fondo, paddingTop: Platform.OS === "ios" ? 54 : 30 },
  pantalla: { flex: 1 },
  barra: {
    flexDirection: "row",
    backgroundColor: color.tarjeta,
    borderTopWidth: 1,
    borderTopColor: color.borde,
    paddingTop: 8,
    paddingBottom: Platform.OS === "ios" ? 28 : 10,
  },
  pestana: { flex: 1, alignItems: "center" },
  icono: { fontSize: 22 },
  textoPestana: { fontSize: 12, color: color.suave, marginTop: 2 },
});
