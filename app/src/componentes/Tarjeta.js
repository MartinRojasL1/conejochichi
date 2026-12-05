import { StyleSheet, Text, View } from "react-native";
import { color, radio } from "../tema";

// Caja blanca con título opcional: la base de casi todo en la app
export default function Tarjeta({ titulo, children, estilo }) {
  return (
    <View style={[estilos.tarjeta, estilo]}>
      {titulo ? <Text style={estilos.titulo}>{titulo}</Text> : null}
      {children}
    </View>
  );
}

const estilos = StyleSheet.create({
  tarjeta: {
    backgroundColor: color.tarjeta,
    borderRadius: radio,
    borderWidth: 1,
    borderColor: color.borde,
    padding: 16,
    marginBottom: 14,
  },
  titulo: { fontSize: 13, fontWeight: "600", color: color.suave, marginBottom: 10, letterSpacing: 0.5 },
});
