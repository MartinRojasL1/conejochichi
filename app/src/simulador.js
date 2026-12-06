// Kaira simulada: para probar la app sin la Raspberry Pi (Ajustes → "Probar sin la Pi").
// Hace lo mismo que kaira_server.py pero dentro del móvil.

let tomas = [
  { id: "demo-1", nombre: "Ibuprofen", dosis: "400 mg", hora: "08:30", activa: true },
  { id: "demo-2", nombre: "Vitamin D", dosis: "1 pill", hora: "20:00", activa: true },
];
let historial = [];
let estadoTemporal = null; // { estado, hasta } para PASTILLA y BAILANDO

const espera = (ms) => new Promise((r) => setTimeout(r, ms));
const hhmm = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

function proxima() {
  const ahora = hhmm(new Date());
  const activas = tomas.filter((t) => t.activa).sort((a, b) => a.hora.localeCompare(b.hora));
  const t = activas.find((x) => x.hora > ahora) ?? activas[0];
  return t ? { nombre: t.nombre, dosis: t.dosis, hora: t.hora } : null;
}

export async function leerEstado() {
  await espera(80);
  const ahora = Date.now();
  let estado = "CERCA";
  if (estadoTemporal && ahora < estadoTemporal.hasta) estado = estadoTemporal.estado;
  return {
    estado,
    persona: true,
    hora: hhmm(new Date()),
    proxima: proxima(),
    demo: true,
  };
}

export async function leerTomas() {
  await espera(80);
  return tomas;
}

export async function guardarTomas(nuevas) {
  await espera(120);
  tomas = nuevas.map((t, i) => ({ ...t, id: t.id ?? `demo-${Date.now()}-${i}` }));
  return tomas;
}

export async function leerHistorial() {
  await espera(80);
  return historial;
}

export async function darPastilla(id) {
  await espera(300);
  const t = tomas.find((x) => x.id === id);
  const d = new Date();
  historial = [
    { fecha: d.toISOString().slice(0, 10), hora: hhmm(d), nombre: t?.nombre ?? "Pill", dosis: t?.dosis ?? "", origen: "app" },
    ...historial,
  ];
  estadoTemporal = { estado: "PASTILLA", hasta: Date.now() + 3000 };
  return { ok: true };
}

export async function bailar() {
  await espera(200);
  estadoTemporal = { estado: "BAILANDO", hasta: Date.now() + 6000 };
  return { ok: true };
}

