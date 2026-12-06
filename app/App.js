import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { Platform, Pressable, StyleSheet, Text, View } from "react-native";
import * as api from "./src/api";
import Ajustes from "./src/componentes/Ajustes";
import { IconoConejo, IconoPastilla } from "./src/componentes/Iconos";
import { borrarAvisosViejos, pedirPermiso } from "./src/notificaciones";
import Inicio from "./src/pantallas/Inicio";
import Pastillas from "./src/pantallas/Pastillas";
import { color } from "./src/tema";

const PESTANAS = [
  { id: "inicio", Icono: IconoConejo, texto: "Conejochichi" },
  { id: "pastillas", Icono: IconoPastilla, texto: "Pills" },
];

export default function App() {
  const [pestana, setPestana] = useState("inicio");
  const [ip, setIp] = useState(api.getIp());
  const [estado, setEstado] = useState(null); // null = sin conexión
  const [ajustes, setAjustes] = useState(false);

  useEffect(() => {
    pedirPermiso().catch(() => {});
    borrarAvisosViejos().catch(() => {});
  }, []);

  const [refresco, setRefresco] = useState(0);
  const refrescar = () => setTimeout(() => setRefresco((n) => n + 1), 150);

  // Preguntar a Kaira cómo está cada 2 s
  useEffect(() => {
    let activo = true;
    async function preguntar() {
      try {
        const datos = await api.leerEstado();
        if (!activo) return;
        setEstado(datos);
      } catch {
        if (activo) setEstado(null);
      }
    }
    preguntar();
    const intervalo = setInterval(preguntar, 2000);
    return () => {
      activo = false;
      clearInterval(intervalo);
    };
  }, [ip, refresco]);

  function conectar(nueva) {
    api.setIp(nueva);
    setIp(api.getIp());
    setEstado(null);
  }

  return (
    <View style={estilos.app}>
      <StatusBar style="dark" />
      <View style={estilos.pantalla}>
        {pestana === "inicio" ? (
          <Inicio
            ip={ip}
            estado={estado}
            onAccion={refrescar}
            onAbrirAjustes={() => setAjustes(true)}
          />
        ) : (
          <Pastillas ip={ip} />
        )}
      </View>

      <View style={estilos.barra}>
        {PESTANAS.map(({ id, Icono, texto }) => {
          const activa = id === pestana;
          return (
            <Pressable key={id} style={estilos.pestana} onPress={() => setPestana(id)} accessibilityRole="tab" accessibilityState={{ selected: activa }}>
              <Icono activo={activa} />
              <Text style={[estilos.textoPestana, activa && { color: color.acento, fontWeight: "700" }]}>{texto}</Text>
            </Pressable>
          );
        })}
      </View>

      <Ajustes
        visible={ajustes}
        ip={ip}
        conectada={estado !== null}
        onConectar={(nueva) => {
          conectar(nueva);
          setAjustes(false);
        }}
        onCerrar={() => setAjustes(false)}
      />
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
  textoPestana: { fontSize: 12, color: color.suave, marginTop: 2 },
});
