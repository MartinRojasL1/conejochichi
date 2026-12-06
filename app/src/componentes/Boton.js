import { ActivityIndicator, Pressable, StyleSheet, Text } from "react-native";
import { color } from "../tema";

// Botón de la app.
// tipo: "principal" (rosa fuerte) · "suave" (rosa claro) · "secundario" (borde)
export default function Boton({ texto, onPress, tipo = "principal", cargando = false, icono = null, estilo }) {
  const colores = {
    principal: { fondo: color.acento, texto: "#fff", borde: color.acento },
    suave: { fondo: color.acentoSuave, texto: color.acento, borde: color.acentoSuave },
    secundario: { fondo: color.tarjeta, texto: color.texto, borde: color.borde },
    peligro: { fondo: color.peligro, texto: "#fff", borde: color.peligro }, // rojo: parar
  }[tipo];

  return (
    <Pressable
      onPress={onPress}
      disabled={cargando}
      accessibilityRole="button"
      style={({ pressed }) => [
        estilos.boton,
        { backgroundColor: colores.fondo, borderColor: colores.borde },
        pressed && { opacity: 0.75, transform: [{ scale: 0.98 }] },
        estilo,
      ]}
    >
      {cargando ? (
        <ActivityIndicator color={colores.texto} />
      ) : (
        <Text style={[estilos.texto, { color: colores.texto }]} numberOfLines={1}>
          {icono ? `${icono}  ` : ""}
          {texto}
        </Text>
      )}
    </Pressable>
  );
}

const estilos = StyleSheet.create({
  boton: { borderRadius: 16, borderWidth: 1, paddingVertical: 15, paddingHorizontal: 14, alignItems: "center", justifyContent: "center" },
  texto: { fontSize: 17, fontWeight: "700" },
});
