// Todas las llamadas a la Raspberry Pi (kaira_server.py) están aquí.
// Si cambia algo en la Pi, solo se toca este archivo.
// Con la IP "demo" la app usa una Kaira simulada (src/simulador.js): sirve para probar sin la Pi.
import * as sim from "./simulador";

const PUERTO = 8080;
export const DEMO = "demo";
let ip = process.env.EXPO_PUBLIC_DEMO === "1" ? DEMO : "10.172.209.241"; // la que sale con `hostname -I` en la Pi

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
    if (respuesta.status === 404) throw new Error("Kaira todavía no sabe hacer esto (falta en la Pi)");
    const datos = await respuesta.json();
    if (!respuesta.ok) throw new Error(datos.error || `Error ${respuesta.status}`);
    return datos;
  } catch (error) {
    if (error.name === "AbortError") throw new Error("Kaira no responde");
    throw error;
  } finally {
    clearTimeout(temporizador);
  }
}

const post = (ruta, cuerpo) => pedir(ruta, { method: "POST", body: JSON.stringify(cuerpo ?? {}) });

// GET /estado → { estado, persona, hora, proxima, movil?: { fuera, segundos, limite } }
export const leerEstado = () => (esDemo() ? sim.leerEstado() : pedir("/estado"));
export const leerTomas = () => (esDemo() ? sim.leerTomas() : pedir("/tomas"));
export const guardarTomas = (tomas) => (esDemo() ? sim.guardarTomas(tomas) : post("/tomas", tomas));
export const leerHistorial = () => (esDemo() ? sim.leerHistorial() : pedir("/historial"));
export const darPastilla = (id) => (esDemo() ? sim.darPastilla(id) : post("/pastilla", id ? { id } : {}));

// Nuevas (la Pi tiene que añadirlas — ver README y Notion)
export const bailar = () => (esDemo() ? sim.bailar() : post("/bailar"));
export const cambiarLimiteMovil = (segundos) =>
  esDemo() ? sim.cambiarLimiteMovil(segundos) : post("/movil", { limite: segundos });
// Normalmente lo llama el Atajo del iPhone, no la app. La app solo lo usa en modo demo.
export const instagram = (abierta) => (esDemo() ? sim.instagram(abierta) : post("/instagram", { abierta }));
