// Todas las llamadas a la Raspberry Pi (kaira_server.py) están aquí.
// Si cambia algo en la Pi, solo se toca este archivo.

const PUERTO = 8080;
let ip = "10.172.209.241"; // la que sale con `hostname -I` en la Pi

export const getIp = () => ip;
export const setIp = (nueva) => {
  ip = nueva.trim();
};
export const urlVideo = () => `http://${ip}:${PUERTO}/video`;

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

export const leerEstado = () => pedir("/estado");
export const leerTomas = () => pedir("/tomas");
export const guardarTomas = (tomas) =>
  pedir("/tomas", { method: "POST", body: JSON.stringify(tomas) });
export const leerHistorial = () => pedir("/historial");
export const darPastilla = (id) =>
  pedir("/pastilla", { method: "POST", body: JSON.stringify(id ? { id } : {}) });
