import { useEffect, useState } from "react";
import { ScrollView, StyleSheet, Text, TextInput, View } from "react-native";
import { WebView } from "react-native-webview";
import * as api from "../api";
import Boton from "../componentes/Boton";
import Tarjeta from "../componentes/Tarjeta";
import { color, radio } from "../tema";

// Cómo mostrar cada estado que manda la Pi
const ESTADOS = {
  ESPERANDO: { emoji: "💤", texto: "Esperando" },
  SIGUIENDO: { emoji: "🐾", texto: "Siguiéndote" },
  CERCA: { emoji: "🥰", texto: "A tu lado" },
  PASTILLA: { emoji: "💊", texto: "Dando una pastilla" },
};

export default function Inicio({ ip, onCambiarIp }) {
  const [estado, setEstado] = useState(null); // null = sin conexión
  const [mensaje, setMensaje] = useState("");
  const [enviando, setEnviando] = useState(false);
  const [ipEscrita, setIpEscrita] = useState(ip);

  // Preguntar a Kaira cómo está cada 2 s
  useEffect(() => {
    let activo = true;
    async function preguntar() {
      try {
        const datos = await api.leerEstado();
        if (activo) setEstado(datos);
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
  }, [ip]);

  async function pastillaAhora() {
    setEnviando(true);
    try {
      await api.darPastilla();
      setMensaje("¡Ahí va tu pastilla! 💊");
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setEnviando(false);
      setTimeout(() => setMensaje(""), 4000);
    }
  }

  const conectada = estado !== null;
  const info = ESTADOS[estado?.estado] ?? { emoji: "❔", texto: "Sin conexión" };

  return (
    <ScrollView contentContainerStyle={estilos.contenido}>
      <View style={estilos.cabecera}>
        <Text style={estilos.titulo}>🐰 Kaira</Text>
        <View style={[estilos.pastilla, { backgroundColor: conectada ? "#e3f4ea" : "#eee" }]}>
          <View style={[estilos.punto, { backgroundColor: conectada ? color.ok : color.apagado }]} />
          <Text style={estilos.textoPastilla}>{conectada ? "Conectada" : "Sin conexión"}</Text>
        </View>
      </View>

      <Tarjeta>
        <View style={estilos.estadoFila}>
          <Text style={estilos.emoji}>{info.emoji}</Text>
          <View style={{ flex: 1 }}>
            <Text style={estilos.estadoTexto}>{conectada ? info.texto : "Kaira no responde"}</Text>
            <Text style={estilos.estadoSub}>
              {conectada
                ? `${estado.persona ? "Te está viendo" : "No ve a nadie"} · ${estado.hora}`
                : "¿Está encendida y en la misma Wi-Fi?"}
            </Text>
          </View>
        </View>
      </Tarjeta>

      {conectada && estado.proxima ? (
        <Tarjeta titulo="PRÓXIMA TOMA">
          <Text style={estilos.proximaHora}>{estado.proxima.hora}</Text>
          <Text style={estilos.proximaNombre}>
            {estado.proxima.nombre}
            {estado.proxima.dosis ? ` · ${estado.proxima.dosis}` : ""}
          </Text>
        </Tarjeta>
      ) : null}

      <Tarjeta titulo="LO QUE VE KAIRA" estilo={{ padding: 0, overflow: "hidden" }}>
        {conectada ? (
          <WebView
            key={ip}
            style={estilos.camara}
            scrollEnabled={false}
            originWhitelist={["*"]}
            source={{
              html: `<html><body style="margin:0;background:#000"><img src="${api.urlVideo()}" style="width:100%;height:100%;object-fit:cover"></body></html>`,
            }}
          />
        ) : (
          <View style={[estilos.camara, estilos.sinCamara]}>
            <Text style={{ color: color.suave }}>Sin imagen</Text>
          </View>
        )}
      </Tarjeta>

      <Boton texto="Dar una pastilla ahora" onPress={pastillaAhora} cargando={enviando} />
      <Text style={estilos.mensaje}>{mensaje}</Text>

      <Tarjeta titulo="CONEXIÓN" estilo={{ marginTop: 10 }}>
        <View style={estilos.ipFila}>
          <TextInput
            style={estilos.ip}
            value={ipEscrita}
            onChangeText={setIpEscrita}
            keyboardType="numbers-and-punctuation"
            autoCapitalize="none"
            autoCorrect={false}
            placeholder="IP de la Pi"
          />
          <Boton texto="Conectar" tipo="secundario" onPress={() => onCambiarIp(ipEscrita)} estilo={{ paddingHorizontal: 16 }} />
        </View>
      </Tarjeta>
    </ScrollView>
  );
}

const estilos = StyleSheet.create({
  contenido: { padding: 20, paddingBottom: 40 },
  cabecera: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 18 },
  titulo: { fontSize: 32, fontWeight: "800", color: color.texto },
  pastilla: { flexDirection: "row", alignItems: "center", borderRadius: 20, paddingHorizontal: 12, paddingVertical: 6 },
  punto: { width: 8, height: 8, borderRadius: 4, marginRight: 6 },
  textoPastilla: { fontSize: 13, color: color.texto },
  estadoFila: { flexDirection: "row", alignItems: "center" },
  emoji: { fontSize: 44, marginRight: 14 },
  estadoTexto: { fontSize: 22, fontWeight: "700", color: color.texto },
  estadoSub: { fontSize: 14, color: color.suave, marginTop: 2 },
  proximaHora: { fontSize: 36, fontWeight: "700", color: color.acento },
  proximaNombre: { fontSize: 16, color: color.texto, marginTop: 2 },
  camara: { width: "100%", aspectRatio: 16 / 9, backgroundColor: "#000", borderRadius: radio },
  sinCamara: { alignItems: "center", justifyContent: "center", backgroundColor: "#eee" },
  mensaje: { textAlign: "center", color: color.suave, minHeight: 24, marginTop: 8 },
  ipFila: { flexDirection: "row", alignItems: "center", gap: 10 },
  ip: {
    flex: 1, borderWidth: 1, borderColor: color.borde, borderRadius: 12,
    padding: 12, fontSize: 16, color: color.texto, backgroundColor: color.fondo,
  },
});
