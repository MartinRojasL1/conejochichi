import { useEffect, useState } from "react";
import { KeyboardAvoidingView, Modal, Platform, StyleSheet, Text, TextInput, View } from "react-native";
import * as api from "../api";
import { color, radio } from "../tema";
import Boton from "./Boton";

// Ventana de ajustes: la IP de la Pi ya no ocupa sitio en la pantalla de Inicio
export default function Ajustes({ visible, ip, conectada, onConectar, onCerrar }) {
  const [ipEscrita, setIpEscrita] = useState(ip);

  useEffect(() => {
    if (visible) setIpEscrita(ip);
  }, [visible, ip]);

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onCerrar}>
      <KeyboardAvoidingView style={estilos.pantalla} behavior={Platform.OS === "ios" ? "padding" : undefined}>
        <Text style={estilos.titulo}>Ajustes</Text>

        <Text style={estilos.etiqueta}>Dirección de Kaira (IP)</Text>
        <TextInput
          style={estilos.campo}
          value={ipEscrita}
          onChangeText={setIpEscrita}
          keyboardType="numbers-and-punctuation"
          autoCapitalize="none"
          autoCorrect={false}
          placeholder="10.172.209.241"
        />
        <Text style={estilos.ayuda}>En la Raspberry Pi: escribe <Text style={estilos.codigo}>hostname -I</Text> y copia el primer número.</Text>

        <View style={[estilos.estado, { backgroundColor: api.esDemo() ? color.avisoSuave : conectada ? color.okSuave : color.acentoSuave }]}>
          <View style={[estilos.punto, { backgroundColor: api.esDemo() ? color.aviso : conectada ? color.ok : color.acento }]} />
          <Text style={estilos.estadoTexto}>
            {api.esDemo() ? "Modo demo: Kaira simulada" : conectada ? "Conectada a Kaira" : "Sin conexión con Kaira"}
          </Text>
        </View>

        <Boton texto="Conectar" onPress={() => onConectar(ipEscrita)} />
        <Boton texto="Probar sin la Pi (modo demo)" icono="🧪" tipo="suave" onPress={() => onConectar(api.DEMO)} estilo={{ marginTop: 10 }} />
        <Boton texto="Cerrar" tipo="secundario" onPress={onCerrar} estilo={{ marginTop: 10 }} />
      </KeyboardAvoidingView>
    </Modal>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: color.fondo, padding: 24 },
  titulo: { fontSize: 28, fontWeight: "800", color: color.texto, marginBottom: 24 },
  etiqueta: { fontSize: 14, fontWeight: "600", color: color.suave, marginBottom: 6 },
  campo: {
    backgroundColor: color.tarjeta, borderRadius: radio, borderWidth: 1, borderColor: color.borde,
    padding: 14, fontSize: 20, color: color.texto,
  },
  ayuda: { fontSize: 13, color: color.suave, marginTop: 8, marginBottom: 20, lineHeight: 18 },
  codigo: { fontFamily: Platform.OS === "ios" ? "Menlo" : "monospace", color: color.texto },
  estado: { flexDirection: "row", alignItems: "center", borderRadius: 12, padding: 12, marginBottom: 20 },
  punto: { width: 10, height: 10, borderRadius: 5, marginRight: 8 },
  estadoTexto: { fontSize: 15, color: color.texto, fontWeight: "600" },
});
