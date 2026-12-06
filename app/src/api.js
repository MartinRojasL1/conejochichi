// Todas las llamadas a la Raspberry Pi (kaira_server.py) están aquí.
// Si cambia algo en la Pi, solo se toca este archivo.
// Con la IP "demo" la app usa una Kaira simulada (src/simulador.js): sirve para probar sin la Pi.
import * as sim from "./simulador";

const PUERTO = 8080;
export const DEMO = "demo";
// La IP de la Pi: la que pasa demo/INICIAR_DEMO.ps1 al arrancar Expo (EXPO_PUBLIC_KAIRA_IP), o la de siempre.
// Se cambia en Ajustes. (La que sale con `hostname -I` en la Pi.)
let ip = process.env.EXPO_PUBLIC_DEMO === "1" ? DEMO : process.env.EXPO_PUBLIC_KAIRA_IP || "10.172.209.241";

export const getIp = () => ip;
export const setIp = (nueva) => {
  ip = nueva.trim();
};
export const esDemo = () => ip.toLowerCase() === DEMO;
export const urlVideo = () => (esDemo() ? null : `http://${ip}:${PUERTO}/video`);

async function pedir(ruta, opciones = {}) {
  // Si la Pi no responde en 5 s, cancelar en vez de quedarse esperando
  const control = new AbortController();
  const temporizador = setTimeout(() => control.abort(), 5000);
  try {
    const respuesta = await fetch(`http://${ip}:${PUERTO}${ruta}`, {
      ...opciones,
      headers: { "Content-Type": "application/json" },
      signal: control.signal,
    });
    if (respuesta.status === 404) throw new Error("Conejochichi can't do this yet (missing on the Pi)");
    const datos = await respuesta.json();
    if (!respuesta.ok) throw new Error(datos.error || `Error ${respuesta.status}`);
    return datos;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Conejochichi isn't answering");
    throw error;
  } finally {
    clearTimeout(temporizador);
  }
}

const post = (ruta, cuerpo) => pedir(ruta, { method: "POST", body: JSON.stringify(cuerpo ?? {}) });

// GET /estado → { estado, persona, hora, proxima }
export const leerEstado = () => (esDemo() ? sim.leerEstado() : pedir("/estado"));
export const leerTomas = () => (esDemo() ? sim.leerTomas() : pedir("/tomas"));
export const guardarTomas = (tomas) => (esDemo() ? sim.guardarTomas(tomas) : post("/tomas", tomas));
export const leerHistorial = () => (esDemo() ? sim.leerHistorial() : pedir("/historial"));
// Movimiento (kaira_server.py): orden "seguir" | "observar" | "lidar" | "stop" | "dist" · dist en metros (0.4–4)
// "lidar": sigue solo con la lidar lo más cercano delante (respaldo si la cámara falla)
// Lo que está haciendo viene en /estado → seguimiento: { orden, dist_objetivo_m, modo, distancia_m, motores }
export const ordenMovimiento = (orden, dist) =>
  esDemo()
    ? sim.ordenMovimiento(orden, dist)
    : pedir("/orden", { method: "POST", body: JSON.stringify(dist == null ? { orden } : { orden, dist }) });
export const darPastilla = (id) => (esDemo() ? sim.darPastilla(id) : post("/pastilla", id ? { id } : {}));
export const bailar = () => (esDemo() ? sim.bailar() : post("/bailar"));
