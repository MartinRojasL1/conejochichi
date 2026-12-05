import { StyleSheet, Text, View } from "react-native";
import { color, radio, sombra } from "../tema";

// Caja blanca con título opcional: la base de casi todo en la app.
// `derecha`: algo pequeño a la derecha del título (por ejemplo la etiqueta EN VIVO)
// `sinRelleno`: el contenido llega hasta el borde (cámara), pero el título sigue con margen
export default function Tarjeta({ titulo, derecha, children, estilo, sinRelleno = false }) {
  return (
    <View style={[estilos.tarjeta, sinRelleno && { padding: 0, overflow: "hidden" }, estilo]}>
      {titulo ? (
        <View style={[estilos.cabecera, sinRelleno && estilos.cabeceraSinRelleno]}>
          <Text style={estilos.titulo}>{titulo}</Text>
          {derecha}
        </View>
      ) : null}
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
    ...sombra,
  },
  cabecera: { flexDirection: "row", alignItems: "center", justifyContent: "space-between", marginBottom: 10 },
  cabeceraSinRelleno: { paddingHorizontal: 16, paddingTop: 14, marginBottom: 12 },
  titulo: { fontSize: 13, fontWeight: "700", color: color.suave, letterSpacing: 0.6 },
});
