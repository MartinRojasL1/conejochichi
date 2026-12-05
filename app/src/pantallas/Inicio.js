import { useState } from "react";
import { Pressable, ScrollView, StyleSheet, Text, View } from "react-native";
import * as api from "../api";
import Boton from "../componentes/Boton";
import Camara from "../componentes/Camara";
import Conejo from "../componentes/Conejo";
import { IconoAjustes } from "../componentes/Iconos";
import Tarjeta from "../componentes/Tarjeta";
import TiempoMovil from "../componentes/TiempoMovil";
import { color, sombra } from "../tema";

// Cómo se ve Kaira en cada estado que manda la Pi
const ESTADOS = {
  ESPERANDO: { cara: "dormida", deco: "z z", texto: "Echando una siesta" },
  SIGUIENDO: { cara: "atenta", deco: null, texto: "Siguiéndote", botar: true },
  CERCA: { cara: "feliz", deco: "♥", texto: "A tu lado" },
  PASTILLA: { cara: "guino", deco: "💊", texto: "Dándote tu pastilla" },
  BAILANDO: { cara: "feliz", deco: "♪ ♫", texto: "¡Bailando!", botar: true },
  AVISO: { cara: "enfadada", deco: "!", texto: "Suelta el móvil…" },
  PIPI: { cara: "enfadada", deco: "💦", texto: "¡Ha hecho pipí!" },
};
const SIN_CONEXION = { cara: "apagada", deco: null, texto: "Kaira no responde" };

export default function Inicio({ ip, estado, limite, onCambiarLimite, onSimularInstagram, onAccion, onAbrirAjustes }) {
  const [mensaje, setMensaje] = useState("");
  const [enviando, setEnviando] = useState(null); // "pastilla" | "bailar" | null

  async function enviar(que, accion, ok) {
    setEnviando(que);
    try {
      await accion();
      setMensaje(ok);
      onAccion?.();
    } catch (error) {
      setMensaje(error.message);
    } finally {
      setEnviando(null);
      setTimeout(() => setMensaje(""), 4000);
    }
  }

  const conectada = estado !== null;
  const demo = api.esDemo();
  const info = conectada ? ESTADOS[estado.estado] ?? ESTADOS.ESPERANDO : SIN_CONEXION;

  return (
    <ScrollView contentContainerStyle={estilos.contenido}>
      <View style={estilos.cabecera}>
        <Text style={estilos.titulo}>Kaira</Text>
        <View style={estilos.cabeceraDerecha}>
          <View style={[estilos.chipEstado, { backgroundColor: demo ? color.avisoSuave : conectada ? color.okSuave : color.acentoSuave }]}>
            <View style={[estilos.punto, { backgroundColor: demo ? color.aviso : conectada ? color.ok : color.acento }]} />
            <Text style={estilos.chipTexto}>{demo ? "Modo demo" : conectada ? "Conectada" : "Sin conexión"}</Text>
          </View>
          <Pressable onPress={onAbrirAjustes} style={estilos.botonAjustes} accessibilityLabel="Ajustes" accessibilityRole="button">
            <IconoAjustes tam={18} colorIcono={color.suave} />
          </Pressable>
        </View>
      </View>

      {/* Kaira grande: su cara cambia con el estado */}
      <Tarjeta estilo={estilos.heroe}>
        <Conejo tam={150} cara={info.cara} deco={info.deco} botar={!!info.botar} />
        <Text style={estilos.estadoTexto}>{info.texto}</Text>
        <Text style={estilos.estadoSub}>
          {conectada
            ? `${estado.persona ? "Te está viendo" : "No ve a nadie"} · ${estado.hora}`
            : "¿Está encendida y en la misma Wi-Fi?"}
        </Text>
        {!conectada ? (
          <Text style={estilos.enlace} onPress={onAbrirAjustes}>
            Cambiar la dirección de Kaira
          </Text>
        ) : null}
      </Tarjeta>

      <View style={estilos.acciones}>
        <Boton
          texto="Pastilla ahora"
          icono="💊"
          onPress={() => enviar("pastilla", () => api.darPastilla(), "¡Ahí va tu pastilla!")}
          cargando={enviando === "pastilla"}
          estilo={{ flex: 1 }}
        />
        <Boton
          texto="¡Baila!"
          icono="💃"
          tipo="suave"
          onPress={() => enviar("bailar", api.bailar, "¡Kaira está bailando!")}
          cargando={enviando === "bailar"}
          estilo={{ flex: 1 }}
        />
      </View>
      <Text style={estilos.mensaje}>{mensaje}</Text>

      {conectada && estado.proxima ? (
        <Tarjeta titulo="PRÓXIMA PASTILLA">
          <View style={estilos.proximaFila}>
            <Text style={estilos.proximaHora}>{estado.proxima.hora}</Text>
            <View style={{ flex: 1 }}>
              <Text style={estilos.proximaNombre}>{estado.proxima.nombre}</Text>
              {estado.proxima.dosis ? <Text style={estilos.proximaDosis}>{estado.proxima.dosis}</Text> : null}
            </View>
          </View>
          <Text style={estilos.nota}>🔔 Te aviso 1 minuto antes.</Text>
        </Tarjeta>
      ) : null}

      <TiempoMovil
        movil={conectada ? estado.movil ?? null : null}
        limite={limite}
        onCambiarLimite={onCambiarLimite}
        onSimularInstagram={demo ? onSimularInstagram : null}
      />

      <Camara ip={ip} conectada={conectada} />
    </ScrollView>
  );
}

const estilos = StyleSheet.create({
  contenido: { padding: 20, paddingBottom: 40 },
  cabecera: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 16 },
  titulo: { fontSize: 34, fontWeight: "800", color: color.texto },
  cabeceraDerecha: { flexDirection: "row", alignItems: "center", gap: 8 },
  chipEstado: { flexDirection: "row", alignItems: "center", borderRadius: 20, paddingHorizontal: 12, paddingVertical: 7 },
  punto: { width: 8, height: 8, borderRadius: 4, marginRight: 6 },
  chipTexto: { fontSize: 13, fontWeight: "600", color: color.texto },
  botonAjustes: {
    width: 36, height: 36, borderRadius: 18, alignItems: "center", justifyContent: "center",
    backgroundColor: color.tarjeta, borderWidth: 1, borderColor: color.borde, ...sombra,
  },
  heroe: { alignItems: "center", paddingVertical: 22, backgroundColor: color.acentoSuave, borderColor: "#f6d3da" },
  estadoTexto: { fontSize: 24, fontWeight: "800", color: color.texto, marginTop: 8 },
  estadoSub: { fontSize: 15, color: color.suave, marginTop: 4 },
  enlace: { fontSize: 15, color: color.acento, fontWeight: "700", marginTop: 12 },
  acciones: { flexDirection: "row", gap: 10 },
  mensaje: { textAlign: "center", color: color.suave, minHeight: 18, marginTop: 6, marginBottom: 4 },
  proximaFila: { flexDirection: "row", alignItems: "center", gap: 14 },
  proximaHora: { fontSize: 40, fontWeight: "800", color: color.acento },
  proximaNombre: { fontSize: 18, fontWeight: "700", color: color.texto },
  proximaDosis: { fontSize: 15, color: color.suave, marginTop: 2 },
  nota: { fontSize: 13, color: color.suave, marginTop: 10 },
});
