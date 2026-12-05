// Kaira simulada: para probar la app sin la Raspberry Pi (Ajustes → "Probar sin la Pi").
// Hace lo mismo que kaira_server.py pero dentro del móvil.

let tomas = [
  { id: "demo-1", nombre: "Ibuprofeno", dosis: "400 mg", hora: "08:30", activa: true },
  { id: "demo-2", nombre: "Vitamina D", dosis: "1 pastilla", hora: "20:00", activa: true },
];
let historial = [];
let estadoTemporal = null; // { estado, hasta } para PASTILLA y BAILANDO
let instagramDesde = null; // ms en que se "abrió" Instagram
let limite = 30; // segundos (demo)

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
  const segundos = instagramDesde ? Math.floor((ahora - instagramDesde) / 1000) : 0;
  const antes = Math.min(60, Math.round(limite / 2));
  let estado = "CERCA";
  if (instagramDesde && segundos >= limite) estado = "PIPI";
  else if (instagramDesde && segundos >= limite - antes) estado = "AVISO";
  else if (estadoTemporal && ahora < estadoTemporal.hasta) estado = estadoTemporal.estado;
  else if (instagramDesde) estado = "ESPERANDO";
  return {
    estado,
    persona: !instagramDesde,
    hora: hhmm(new Date()),
    proxima: proxima(),
    movil: { fuera: !!instagramDesde, segundos, limite },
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
    { fecha: d.toISOString().slice(0, 10), hora: hhmm(d), nombre: t?.nombre ?? "Pastilla", dosis: t?.dosis ?? "", origen: "app" },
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

export async function cambiarLimiteMovil(segundos) {
  await espera(80);
  limite = segundos;
  return { limite };
}

// Lo que haría el Atajo del iPhone al abrir / cerrar Instagram
export async function instagram(abierta) {
  await espera(80);
  instagramDesde = abierta ? Date.now() : null;
  return { abierta };
}
