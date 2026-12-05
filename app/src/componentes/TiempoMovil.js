import { Pressable, StyleSheet, Text, View } from "react-native";
import { color } from "../tema";
import Boton from "./Boton";
import Tarjeta from "./Tarjeta";

// Límites que se pueden elegir (en segundos). 30 s es para la demo.
export const LIMITES = [
  { s: 30, texto: "30 s" },
  { s: 300, texto: "5 min" },
  { s: 900, texto: "15 min" },
  { s: 1800, texto: "30 min" },
];

const mmss = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

// Cuánto tiempo llevas en Instagram (lo avisa un Atajo del iPhone a la Pi: POST /instagram).
// Si pasa del límite, Kaira hace pipí. Un minuto antes avisa con una notificación.
// `movil` viene de la Pi: { fuera, segundos, limite } (fuera = Instagram abierta; null si la Pi aún no lo manda)
export default function TiempoMovil({ movil, limite, onCambiarLimite, onSimularInstagram }) {
  const fuera = movil?.fuera;
  const usado = movil?.segundos ?? 0;
  const fraccion = Math.min(1, usado / limite);
  const queda = Math.max(0, limite - usado);
  // Mismo momento que el aviso: 1 minuto antes (o a mitad de tiempo con límites cortos)
  const avisando = usado >= limite - Math.min(60, Math.round(limite / 2));
  const tono = fraccion >= 1 ? color.peligro : avisando ? color.aviso : color.ok;

  let titulo, texto;
  if (!movil) {
    titulo = "Kaira aún no vigila Instagram";
    texto = "Falta en la Pi y el Atajo del iPhone (ver Notion).";
  } else if (!fuera) {
    titulo = "Instagram está cerrada";
    texto = "Kaira está tranquila.";
  } else if (fraccion >= 1) {
    titulo = "¡Kaira ha hecho pipí! 💦";
    texto = "Cierra Instagram para que se calme.";
  } else {
    titulo = `${mmss(usado)} en Instagram`;
    texto = avisando ? `¡Cuidado! En ${mmss(queda)} Kaira hace pipí` : `Si sigues ${mmss(queda)} más, Kaira hace pipí`;
  }

  return (
    <Tarjeta titulo="TIEMPO EN INSTAGRAM">
      <Text style={estilos.titulo}>{titulo}</Text>
      <Text style={[estilos.texto, fuera && avisando && { color: tono, fontWeight: "600" }]}>{texto}</Text>

      {fuera ? (
        <View style={estilos.barra}>
          <View style={[estilos.relleno, { width: `${fraccion * 100}%`, backgroundColor: tono }]} />
        </View>
      ) : null}

      <Text style={estilos.etiqueta}>Kaira hace pipí después de</Text>
      <View style={estilos.chips}>
        {LIMITES.map((l) => {
          const activo = l.s === limite;
          return (
            <Pressable
              key={l.s}
              onPress={() => onCambiarLimite(l.s)}
              style={[estilos.chip, activo && estilos.chipActivo]}
              accessibilityRole="button"
              accessibilityState={{ selected: activo }}
            >
              <Text style={[estilos.chipTexto, activo && estilos.chipTextoActivo]}>{l.texto}</Text>
            </Pressable>
          );
        })}
      </View>
      <Text style={estilos.nota}>🔔 Te aviso 1 minuto antes de que haga pipí (con 30 s, a los 15 s).</Text>

      {onSimularInstagram ? (
        <Boton
          texto={fuera ? "Simular: cerrar Instagram" : "Simular: abrir Instagram"}
          icono="📱"
          tipo="secundario"
          onPress={() => onSimularInstagram(!fuera)}
          estilo={{ marginTop: 12 }}
        />
      ) : null}
    </Tarjeta>
  );
}

const estilos = StyleSheet.create({
  titulo: { fontSize: 20, fontWeight: "700", color: color.texto },
  texto: { fontSize: 15, color: color.suave, marginTop: 2 },
  barra: { height: 10, borderRadius: 5, backgroundColor: color.fondo, marginTop: 12, overflow: "hidden", borderWidth: 1, borderColor: color.borde },
  relleno: { height: "100%", borderRadius: 5 },
  etiqueta: { fontSize: 13, color: color.suave, marginTop: 16, marginBottom: 8 },
  chips: { flexDirection: "row", gap: 8 },
  chip: { flex: 1, alignItems: "center", paddingVertical: 9, borderRadius: 12, borderWidth: 1, borderColor: color.borde, backgroundColor: color.fondo },
  chipActivo: { backgroundColor: color.acento, borderColor: color.acento },
  chipTexto: { fontSize: 14, fontWeight: "600", color: color.texto },
  chipTextoActivo: { color: "#fff" },
  nota: { fontSize: 13, color: color.suave, marginTop: 12 },
});
