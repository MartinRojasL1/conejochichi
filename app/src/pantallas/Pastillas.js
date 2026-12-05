import { useCallback, useEffect, useState } from "react";
import { Pressable, RefreshControl, ScrollView, StyleSheet, Switch, Text, View } from "react-native";
import * as api from "../api";
import Boton from "../componentes/Boton";
import EditorToma from "../componentes/EditorToma";
import Tarjeta from "../componentes/Tarjeta";
import { programarTomas } from "../notificaciones";
import { color } from "../tema";

function nombreDelDia(fecha) {
  const hoy = new Date();
  const ayer = new Date(hoy.getTime() - 864e5);
  const iso = (d) => d.toISOString().slice(0, 10);
  if (fecha === iso(hoy)) return "Hoy";
  if (fecha === iso(ayer)) return "Ayer";
  const [, mes, dia] = fecha.split("-");
  return `${Number(dia)}/${Number(mes)}`;
}

export default function Pastillas({ ip }) {
  const [tomas, setTomas] = useState([]);
  const [historial, setHistorial] = useState([]);
  const [cargando, setCargando] = useState(false);
  const [error, setError] = useState("");
  const [editando, setEditando] = useState(null); // null = cerrado, {} = nueva, toma = editar

  const cargar = useCallback(async () => {
    setCargando(true);
    try {
      const [t, h] = await Promise.all([api.leerTomas(), api.leerHistorial()]);
      setTomas(t);
      setHistorial(h);
      setError("");
      programarTomas(t).catch(() => {});
    } catch (e) {
      setError(e.message);
    } finally {
      setCargando(false);
    }
  }, []);

  useEffect(() => {
    cargar();
  }, [cargar, ip]);

  // Manda la lista entera a la Pi y reprograma los avisos del iPhone
  async function guardar(nuevas) {
    try {
      const guardadas = await api.guardarTomas(nuevas);
      setTomas(guardadas);
      setError("");
      await programarTomas(guardadas);
    } catch (e) {
      setError(e.message);
    }
  }

  function alGuardarEditor(toma) {
    const nuevas = toma.id ? tomas.map((t) => (t.id === toma.id ? toma : t)) : [...tomas, toma];
    nuevas.sort((a, b) => a.hora.localeCompare(b.hora));
    setEditando(null);
    guardar(nuevas);
  }

  function alBorrar(toma) {
    setEditando(null);
    guardar(tomas.filter((t) => t.id !== toma.id));
  }

  return (
    <ScrollView
      contentContainerStyle={estilos.contenido}
      refreshControl={<RefreshControl refreshing={cargando} onRefresh={cargar} />}
    >
      <Text style={estilos.titulo}>Pastillas</Text>
      <Text style={estilos.subtitulo}>🔔 Kaira te avisa 1 minuto antes de cada toma.</Text>
      {error ? <Text style={estilos.error}>{error}</Text> : null}

      <Tarjeta titulo="TOMAS DE CADA DÍA">
        {tomas.length === 0 ? <Text style={estilos.vacio}>Aún no hay tomas</Text> : null}
        {tomas.map((toma, i) => (
          <Pressable
            key={toma.id}
            onPress={() => setEditando(toma)}
            style={[estilos.toma, i > 0 && estilos.separador]}
          >
            <Text style={[estilos.tomaHora, !toma.activa && estilos.apagada]}>{toma.hora}</Text>
            <View style={{ flex: 1 }}>
              <Text style={[estilos.tomaNombre, !toma.activa && estilos.apagada]}>{toma.nombre}</Text>
              {toma.dosis ? <Text style={estilos.tomaDosis}>{toma.dosis}</Text> : null}
            </View>
            <Switch
              value={toma.activa}
              trackColor={{ false: color.borde, true: color.acento }}
              thumbColor="#ffffff"
              activeThumbColor="#ffffff"
              ios_backgroundColor={color.borde}
              onValueChange={(activa) =>
                guardar(tomas.map((t) => (t.id === toma.id ? { ...t, activa } : t)))
              }
            />
          </Pressable>
        ))}
        <Boton texto="+ Añadir toma" tipo="secundario" onPress={() => setEditando({})} estilo={{ marginTop: 12 }} />
      </Tarjeta>

      <Tarjeta titulo="HISTORIAL">
        {historial.length === 0 ? <Text style={estilos.vacio}>Todavía no ha dado ninguna pastilla</Text> : null}
        {historial.slice(0, 20).map((h, i) => (
          <View key={`${h.fecha}-${h.hora}-${i}`} style={[estilos.registro, i > 0 && estilos.separador]}>
            <Text style={estilos.check}>✓</Text>
            <View style={{ flex: 1 }}>
              <Text style={estilos.registroNombre}>
                {h.nombre}
                {h.dosis ? ` · ${h.dosis}` : ""}
              </Text>
              <Text style={estilos.registroCuando}>
                {nombreDelDia(h.fecha)} a las {h.hora} · {h.origen === "horario" ? "a su hora" : "desde la app"}
              </Text>
            </View>
          </View>
        ))}
      </Tarjeta>

      <EditorToma
        visible={editando !== null}
        toma={editando?.id ? editando : null}
        onGuardar={alGuardarEditor}
        onBorrar={alBorrar}
        onCerrar={() => setEditando(null)}
      />
    </ScrollView>
  );
}

const estilos = StyleSheet.create({
  contenido: { padding: 20, paddingBottom: 40 },
  titulo: { fontSize: 34, fontWeight: "800", color: color.texto },
  subtitulo: { fontSize: 15, color: color.suave, marginTop: 4, marginBottom: 18 },
  error: { color: color.peligro, marginBottom: 12 },
  vacio: { color: color.suave, paddingVertical: 8 },
  toma: { flexDirection: "row", alignItems: "center", paddingVertical: 12 },
  separador: { borderTopWidth: 1, borderTopColor: color.borde },
  tomaHora: { fontSize: 26, fontWeight: "800", color: color.acento, width: 92 },
  tomaNombre: { fontSize: 17, fontWeight: "600", color: color.texto },
  tomaDosis: { fontSize: 14, color: color.suave, marginTop: 2 },
  apagada: { color: color.apagado },
  registro: { flexDirection: "row", alignItems: "center", paddingVertical: 10 },
  check: { fontSize: 18, color: color.ok, width: 30, fontWeight: "700" },
  registroNombre: { fontSize: 16, color: color.texto },
  registroCuando: { fontSize: 13, color: color.suave, marginTop: 2 },
});
