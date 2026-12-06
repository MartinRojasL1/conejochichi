import { useEffect, useState } from "react";
import { Pressable, StyleSheet, Text, View } from "react-native";
import * as api from "../api";
import { color } from "../tema";
import Boton from "./Boton";
import Tarjeta from "./Tarjeta";

// Follow / Watch / Stop desde la app. Manda POST /orden a kaira_server.py; lo que está haciendo
// llega en /estado → seguimiento: { orden, dist_objetivo_m, modo, distancia_m, motores }.
const DISTANCIAS = [0.6, 1.0, 1.5, 2.0]; // metros

const ORDENES = {
  seguir: { texto: "FOLLOWING", fondo: color.ok },
  observar: { texto: "WATCHING", fondo: color.aviso },
  lidar: { texto: "LIDAR FOLLOW", fondo: color.ok },
  stop: { texto: "STOPPED", fondo: color.apagado },
};

// El "modo" que manda la Pi (en español, de la terminal) en palabras para la app
function describir(s) {
  const m = (s.modo || "").toLowerCase();
  if (m.includes("error")) return "Control error: wheels stopped";
  if (s.orden === "stop") return "Motors off";
  if (s.orden === "lidar" && (m.includes("sin persona") || m.includes("esperando") || s.distancia_m == null))
    return "Lidar: stand in front of her and press Lidar follow";
  if (m.includes("sin persona")) return "Nobody in sight: staying put";
  if (m.includes("arrancando") || m.includes("esperando")) return "Starting camera and lidar…";
  if (m.includes("caida")) return "Possible fall: only watching";
  if (m.includes("obstaculo")) return "Something in front: not moving";
  if (m.includes("avanza") && !m.includes("antes")) return "Coming to you";
  if (m.includes("gira")) return "Turning towards you";
  if (m.includes("en distancia")) return "Right next to you";
  if (m.includes("sin distancia")) return "Sees you, but the lidar can't measure you";
  return "Keeping you in view";
}

export default function Movimiento({ seguimiento, conectada, onCambio }) {
  const [enviando, setEnviando] = useState(null);
  const [mensaje, setMensaje] = useState("");
  // Lo que respondió la Pi a la última orden, hasta que llegue el siguiente /estado
  const [local, setLocal] = useState(null);
  useEffect(() => setLocal(null), [seguimiento]);
  const s = local ?? seguimiento;

  async function enviar(orden, dist) {
    setEnviando(orden === "dist" ? `d${dist}` : orden);
    try {
      const r = await api.ordenMovimiento(orden, dist);
      if (r?.seguimiento) setLocal(r.seguimiento);
      setMensaje("");
      onCambio?.();
    } catch (error) {
      setMensaje(error.message);
      setTimeout(() => setMensaje(""), 4000);
    } finally {
      setEnviando(null);
    }
  }

  const info = s ? ORDENES[s.orden] ?? ORDENES.stop : null;
  const etiqueta = (
    <View style={[estilos.etiqueta, { backgroundColor: info ? info.fondo : color.apagado }]}>
      <Text style={estilos.etiquetaTexto}>{info ? info.texto : "OFFLINE"}</Text>
    </View>
  );

  if (!s) {
    return (
      <Tarjeta titulo="MOVEMENT" derecha={etiqueta}>
        <Text style={estilos.titulo}>{conectada ? "This Pi version can't move yet" : "Conejochichi isn't connected"}</Text>
        <Text style={estilos.texto}>
          {conectada ? "Update kaira_server.py on the Pi." : "When Conejochichi connects you can make her follow you from here."}
        </Text>
      </Tarjeta>
    );
  }

  return (
    <Tarjeta titulo="MOVEMENT" derecha={etiqueta}>
      <Text style={estilos.titulo}>{describir(s)}</Text>
      <Text style={estilos.texto}>
        {s.distancia_m != null ? `Sees you at ${s.distancia_m.toFixed(2)} m` : "No distance"}
        {(s.orden === "seguir" || s.orden === "lidar") && s.dist_objetivo_m != null ? ` · stays at ${s.dist_objetivo_m.toFixed(1)} m` : ""}
        {s.motores === false ? " · no motors (test)" : ""}
      </Text>

      <View style={estilos.fila}>
        <Boton
          texto="Follow"
          icono="🐾"
          tipo={s.orden === "seguir" ? "principal" : "suave"}
          onPress={() => enviar("seguir")}
          cargando={enviando === "seguir"}
          estilo={{ flex: 1 }}
        />
        <Boton
          texto="Watch"
          icono="👀"
          tipo={s.orden === "observar" ? "principal" : "suave"}
          onPress={() => enviar("observar")}
          cargando={enviando === "observar"}
          estilo={{ flex: 1 }}
        />
      </View>
      <Boton
        texto={s.orden === "lidar" ? "Lidar follow (find again)" : "Lidar follow (no camera)"}
        icono="📡"
        tipo={s.orden === "lidar" ? "principal" : "secundario"}
        onPress={() => enviar("lidar")}
        cargando={enviando === "lidar"}
        estilo={{ marginTop: 10 }}
      />
      <Boton texto="Stop" icono="✋" tipo="peligro" onPress={() => enviar("stop")} cargando={enviando === "stop"} estilo={{ marginTop: 10 }} />

      <Text style={estilos.etiquetaDist}>Distance she keeps</Text>
      <View style={estilos.chips}>
        {DISTANCIAS.map((d) => {
          const elegida = s.dist_objetivo_m != null && Math.abs(s.dist_objetivo_m - d) < 0.01;
          return (
            <Pressable
              key={d}
              onPress={() => enviar("dist", d)}
              disabled={enviando !== null}
              style={[estilos.chip, elegida && estilos.chipActivo]}
              accessibilityRole="button"
              accessibilityState={{ selected: elegida }}
            >
              <Text style={[estilos.chipTexto, elegida && estilos.chipTextoActivo]}>{d.toFixed(1)} m</Text>
            </Pressable>
          );
        })}
      </View>
      {mensaje ? <Text style={estilos.error}>{mensaje}</Text> : null}
      <Text style={estilos.nota}>Watch: she turns to keep you in view, without coming closer.</Text>
      <Text style={estilos.nota}>
        Lidar follow: backup without the camera. She follows the closest thing in front of her (it can't tell
        people from chairs).
      </Text>
    </Tarjeta>
  );
}

const estilos = StyleSheet.create({
  etiqueta: { borderRadius: 10, paddingHorizontal: 8, paddingVertical: 3 },
  etiquetaTexto: { fontSize: 11, fontWeight: "800", color: "#fff", letterSpacing: 0.5 },
  titulo: { fontSize: 18, fontWeight: "700", color: color.texto },
  texto: { fontSize: 15, color: color.suave, marginTop: 4, marginBottom: 12 },
  fila: { flexDirection: "row", gap: 10 },
  etiquetaDist: { fontSize: 13, fontWeight: "600", color: color.suave, marginTop: 14, marginBottom: 8 },
  chips: { flexDirection: "row", gap: 8 },
  chip: { flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: 12, borderWidth: 1, borderColor: color.borde, backgroundColor: color.fondo },
  chipActivo: { backgroundColor: color.acento, borderColor: color.acento },
  chipTexto: { fontSize: 14, fontWeight: "600", color: color.texto },
  chipTextoActivo: { color: "#fff" },
  error: { color: color.peligro, marginTop: 10, textAlign: "center" },
  nota: { fontSize: 13, color: color.suave, marginTop: 10 },
});
