import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";
import { color } from "../tema";

// Botón de la app. tipo: "principal" (rosa) o "secundario" (borde)
export default function Boton({ texto, onPress, tipo = "principal", cargando = false, estilo }) {
  const principal = tipo === "principal";
  return (
    <Pressable
      onPress={onPress}
      disabled={cargando}
      style={({ pressed }) => [
        estilos.boton,
        principal ? estilos.principal : estilos.secundario,
        pressed && { opacity: 0.7 },
        estilo,
      ]}
    >
      {cargando ? (
        <ActivityIndicator color={principal ? "#fff" : color.acento} />
      ) : (
        <Text style={[estilos.texto, { color: principal ? "#fff" : color.texto }]}>{texto}</Text>
      )}
    </Pressable>
  );
}

const estilos = StyleSheet.create({
  boton: { borderRadius: 14, paddingVertical: 15, alignItems: "center" },
  principal: { backgroundColor: color.acento },
  secundario: { backgroundColor: color.fondo, borderWidth: 1, borderColor: color.borde },
  texto: { fontSize: 17, fontWeight: "600" },
});
