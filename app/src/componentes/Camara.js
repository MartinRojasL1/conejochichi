import { useEffect, useState } from "react";
import { Image, Platform, StyleSheet, Text, View } from "react-native";
import { WebView } from "react-native-webview";
import * as api from "../api";
import { color } from "../tema";
import Tarjeta from "./Tarjeta";

// Lo que ve Kaira. Si no hay conexión o la cámara falla, muestra "Cámara no disponible".
export default function Camara({ ip, conectada }) {
  const [fallo, setFallo] = useState(false);

  useEffect(() => setFallo(false), [ip, conectada]);

  const demo = api.esDemo();
  const disponible = conectada && !fallo && !demo;
  const enVivo = (
    <View style={[estilos.etiqueta, { backgroundColor: disponible ? color.acento : color.apagado }]}>
      {disponible ? <View style={estilos.puntoVivo} /> : null}
      <Text style={estilos.etiquetaTexto}>{disponible ? "LIVE" : "NO SIGNAL"}</Text>
    </View>
  );

  return (
    <Tarjeta titulo="WHAT KAIRA SEES" derecha={enVivo} sinRelleno>
      {disponible ? (
        Platform.OS === "web" ? (
          // En el navegador (vista previa) el vídeo MJPEG va en una imagen normal
          <Image key={ip} source={{ uri: api.urlVideo() }} style={estilos.video} resizeMode="cover" onError={() => setFallo(true)} />
        ) : (
          <WebView
            key={ip}
            style={estilos.video}
            scrollEnabled={false}
            originWhitelist={["*"]}
            onMessage={(e) => e.nativeEvent.data === "fallo" && setFallo(true)}
            onError={() => setFallo(true)}
            source={{
              html: `<html><body style="margin:0;background:#000">
                <img src="${api.urlVideo()}" style="width:100%;height:100%;object-fit:cover"
                  onerror="window.ReactNativeWebView.postMessage('fallo')">
              </body></html>`,
            }}
          />
        )
      ) : (
        <View style={[estilos.video, estilos.sinVideo]}>
          <View style={estilos.camaraIcono}>
            <View style={estilos.lente} />
            <View style={estilos.tachado} />
          </View>
          <Text style={estilos.sinTitulo}>Camera not available</Text>
          <Text style={estilos.sinTexto}>
            {demo
              ? "Demo mode: the camera only works with the Pi."
              : conectada
                ? "Conejochichi is on, but her camera isn't sending a picture."
                : "When Conejochichi connects, you'll see what she sees here."}
          </Text>
        </View>
      )}
    </Tarjeta>
  );
}

const estilos = StyleSheet.create({
  video: { width: "100%", aspectRatio: 16 / 9, backgroundColor: "#000" },
  sinVideo: { backgroundColor: color.fondo, alignItems: "center", justifyContent: "center", paddingHorizontal: 30 },
  camaraIcono: { width: 54, height: 38, borderRadius: 10, borderWidth: 3, borderColor: color.apagado, alignItems: "center", justifyContent: "center", marginBottom: 12 },
  lente: { width: 16, height: 16, borderRadius: 8, borderWidth: 3, borderColor: color.apagado },
  tachado: { position: "absolute", width: 66, height: 3, borderRadius: 2, backgroundColor: color.apagado, transform: [{ rotate: "-35deg" }] },
  sinTitulo: { fontSize: 17, fontWeight: "700", color: color.texto },
  sinTexto: { fontSize: 14, color: color.suave, textAlign: "center", marginTop: 4, lineHeight: 19 },
  etiqueta: { flexDirection: "row", alignItems: "center", borderRadius: 10, paddingHorizontal: 8, paddingVertical: 3 },
  puntoVivo: { width: 6, height: 6, borderRadius: 3, backgroundColor: "#fff", marginRight: 5 },
  etiquetaTexto: { color: "#fff", fontSize: 11, fontWeight: "800", letterSpacing: 0.5 },
});
