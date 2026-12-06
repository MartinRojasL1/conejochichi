import { useEffect, useState } from "react";
import { KeyboardAvoidingView, Modal, Platform, StyleSheet, Text, TextInput, View } from "react-native";
import { color, radio } from "../tema";
import Boton from "./Boton";

// Ventana para crear o editar una toma. `toma` = null para crear una nueva.
export default function EditorToma({ visible, toma, onGuardar, onBorrar, onCerrar }) {
  const [nombre, setNombre] = useState("");
  const [dosis, setDosis] = useState("");
  const [hora, setHora] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (visible) {
      setNombre(toma?.nombre ?? "");
      setDosis(toma?.dosis ?? "");
      setHora(toma?.hora ?? "");
      setError("");
    }
  }, [visible, toma]);

  function guardar() {
    const partes = hora.trim().match(/^(\d{1,2})[:.](\d{2})$/);
    if (!nombre.trim()) return setError("Give it a name, e.g. Vitamin D");
    if (!partes || Number(partes[1]) > 23 || Number(partes[2]) > 59)
      return setError("Write the time like this: 08:30");
    onGuardar({
      ...toma,
      nombre: nombre.trim(),
      dosis: dosis.trim(),
      hora: `${partes[1].padStart(2, "0")}:${partes[2]}`,
      activa: toma?.activa ?? true,
    });
  }

  return (
    <Modal visible={visible} animationType="slide" presentationStyle="pageSheet" onRequestClose={onCerrar}>
      <KeyboardAvoidingView
        style={estilos.pantalla}
        behavior={Platform.OS === "ios" ? "padding" : undefined}
      >
        <Text style={estilos.titulo}>{toma ? "Edit dose" : "New dose"}</Text>

        <Text style={estilos.etiqueta}>Time</Text>
        <TextInput
          style={[estilos.campo, estilos.hora]}
          value={hora}
          onChangeText={setHora}
          placeholder="08:30"
          keyboardType="numbers-and-punctuation"
          maxLength={5}
        />

        <Text style={estilos.etiqueta}>Name</Text>
        <TextInput style={estilos.campo} value={nombre} onChangeText={setNombre} placeholder="Vitamin D" maxLength={40} />

        <Text style={estilos.etiqueta}>Amount</Text>
        <TextInput style={estilos.campo} value={dosis} onChangeText={setDosis} placeholder="1 pill" maxLength={40} />

        <Text style={estilos.error}>{error}</Text>

        <Boton texto="Save" onPress={guardar} />
        <Boton texto="Cancel" tipo="secundario" onPress={onCerrar} estilo={{ marginTop: 10 }} />
        {toma && onBorrar ? (
          <Text style={estilos.borrar} onPress={() => onBorrar(toma)}>
            Delete this dose
          </Text>
        ) : null}
      </KeyboardAvoidingView>
    </Modal>
  );
}

const estilos = StyleSheet.create({
  pantalla: { flex: 1, backgroundColor: color.fondo, padding: 24 },
  titulo: { fontSize: 26, fontWeight: "700", color: color.texto, marginBottom: 24 },
  etiqueta: { fontSize: 14, color: color.suave, marginBottom: 6 },
  campo: {
    backgroundColor: color.tarjeta,
    borderRadius: radio,
    borderWidth: 1,
    borderColor: color.borde,
    padding: 14,
    fontSize: 17,
    color: color.texto,
    marginBottom: 16,
  },
  hora: { fontSize: 40, fontWeight: "600", textAlign: "center" },
  error: { color: color.peligro, minHeight: 22, marginBottom: 8, textAlign: "center" },
  borrar: { color: color.peligro, textAlign: "center", marginTop: 24, fontSize: 16 },
});
