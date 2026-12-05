"""web.py — DUEÑO: D. La web app de Kaira para el móvil.

La Pi sirve una página que en el iPhone se usa como una app:
  1. Abrir en Safari:  http://<nombre-de-la-pi>.local:8080   (p. ej. http://antares.local:8080)
  2. Compartir -> "Añadir a pantalla de inicio"  => icono de Kaira como una app.
Funciona sin internet: basta con que el móvil y la Pi estén en la misma red Wi-Fi.

Desde la app se puede:
  - ver qué está haciendo Kaira y su hora,
  - poner hasta 4 horas de pastilla (se guardan en horario.json y sobreviven al apagado),
  - soltar una pastilla ahora.
Cada vez que se abre, la app le pasa a Kaira la hora del móvil (por si la Pi no tiene red).

API (JSON), por si la usa otra cosa (p. ej. los atajos del iPhone en el paso 2):
  GET  /api/estado     -> {"estado", "hora", "horario": [{"hora": "09:00", "activa": true}, ...]}
  POST /api/horario    <- {"horario": [{"hora": "09:00", "activa": true}, ...]}
  POST /api/pastilla   -> suelta una pastilla ahora
  POST /api/hora       <- {"epoch": 1765000000.0}   hora del móvil

El servidor vive en su propio hilo: nunca bloquea el bucle de Kaira.
"""
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import config
import kaira

_servidor = None


# ---- Guardar y cargar el horario ---------------------------------------------------
def _ruta_horario():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), config.ARCHIVO_HORARIO)


def _horario_a_json():
    return [{"hora": f"{h:02d}:{m:02d}", "activa": activa} for h, m, activa in kaira.get_horario()]


def _aplicar_horario(lista):
    """Valida y aplica una lista [{"hora": "HH:MM", "activa": bool}, ...]. Lanza ValueError si está mal."""
    nuevo = []
    for item in lista[:4]:
        h, m = (int(x) for x in str(item["hora"]).split(":"))
        if not (0 <= h < 24 and 0 <= m < 60):
            raise ValueError("hora fuera de rango")
        nuevo.append((h, m, bool(item.get("activa", True))))
    while len(nuevo) < 4:
        nuevo.append((0, 0, False))
    for i, (h, m, activa) in enumerate(nuevo):
        kaira.set_horario(i, h, m, activa)


def _guardar_horario():
    with open(_ruta_horario(), "w", encoding="utf-8") as f:
        json.dump(_horario_a_json(), f, indent=2)


def _cargar_horario():
    try:
        with open(_ruta_horario(), encoding="utf-8") as f:
            _aplicar_horario(json.load(f))
        print("[web] horario cargado de", config.ARCHIVO_HORARIO)
    except FileNotFoundError:
        pass                                   # primera vez: se usa HORARIO_INICIAL
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
        print(f"[web] {config.ARCHIVO_HORARIO} no es válido ({e}): uso el horario inicial")


# ---- Servidor ------------------------------------------------------------------------------
class _Manejador(BaseHTTPRequestHandler):
    def log_message(self, *args):              # sin un mensaje por cada petición
        pass

    def _responder(self, codigo, cuerpo, tipo="application/json"):
        datos = cuerpo.encode("utf-8") if isinstance(cuerpo, str) else cuerpo
        self.send_response(codigo)
        self.send_header("Content-Type", f"{tipo}; charset=utf-8")
        self.send_header("Content-Length", str(len(datos)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(datos)

    def _json(self, codigo, objeto):
        self._responder(codigo, json.dumps(objeto))

    def _leer_json(self):
        largo = int(self.headers.get("Content-Length", 0))
        return json.loads(self.rfile.read(largo) or b"{}")

    def do_GET(self):
        if self.path in ("/", "/index.html"):
            self._responder(200, PAGINA, "text/html")
        elif self.path == "/api/estado":
            t = kaira.hora_local()
            self._json(200, {
                "estado": kaira.estado(),
                "hora": f"{t.tm_hour:02d}:{t.tm_min:02d}" if kaira.reloj_en_hora() else None,
                "horario": _horario_a_json(),
            })
        else:
            self._json(404, {"error": "no existe"})

    def do_POST(self):
        try:
            if self.path == "/api/horario":
                _aplicar_horario(self._leer_json()["horario"])
                _guardar_horario()
                print("[web] horario nuevo:", ", ".join(h["hora"] for h in _horario_a_json() if h["activa"]))
                self._json(200, {"ok": True, "horario": _horario_a_json()})
            elif self.path == "/api/pastilla":
                kaira.pedir_pastilla()
                print("[web] pastilla pedida desde el móvil")
                self._json(200, {"ok": True})
            elif self.path == "/api/hora":
                kaira.fijar_hora_desde_movil(float(self._leer_json()["epoch"]))
                self._json(200, {"ok": True})
            else:
                self._json(404, {"error": "no existe"})
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as e:
            self._json(400, {"error": f"datos no válidos: {e}"})


def iniciar():
    global _servidor
    _cargar_horario()
    try:
        _servidor = ThreadingHTTPServer(("0.0.0.0", config.WEB_PUERTO), _Manejador)
    except OSError as e:
        print(f"[web] no puedo abrir el puerto {config.WEB_PUERTO} ({e}): Kaira sigue sin web")
        return
    threading.Thread(target=_servidor.serve_forever, daemon=True).start()
    print(f"[web] app en http://<nombre-de-la-pi>.local:{config.WEB_PUERTO}  "
          f"(en este ordenador: http://localhost:{config.WEB_PUERTO})")


def actualizar():
    pass                                       # el servidor trabaja en su propio hilo


# ---- La página (HTML + CSS + JS en un solo bloque) ---------------------------------------------
PAGINA = """<!DOCTYPE html>
<html lang="es">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Kaira">
<meta name="theme-color" content="#fdf6ee">
<title>Kaira</title>
<link rel="apple-touch-icon" href="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 100 100'%3E%3Crect width='100' height='100' fill='%23fdf6ee'/%3E%3Ctext x='50' y='70' font-size='60' text-anchor='middle'%3E%F0%9F%90%B0%3C/text%3E%3C/svg%3E">
<style>
  :root { --fondo:#fdf6ee; --tarjeta:#fff; --texto:#3a2e2a; --suave:#8a7b74; --acento:#e88a9a; --borde:#eadfd6; }
  * { box-sizing:border-box; }
  body { margin:0; padding:24px 18px calc(24px + env(safe-area-inset-bottom)); background:var(--fondo);
         color:var(--texto); font:17px/1.4 -apple-system, system-ui, sans-serif; }
  h1 { font-size:28px; margin:0 0 4px; }
  .estado { color:var(--suave); margin:0 0 20px; }
  .tarjeta { background:var(--tarjeta); border:1px solid var(--borde); border-radius:16px; padding:16px; margin-bottom:16px; }
  h2 { font-size:18px; margin:0 0 12px; }
  .fila { display:flex; align-items:center; justify-content:space-between; padding:10px 0; border-top:1px solid var(--borde); }
  .fila:first-of-type { border-top:none; }
  input[type=time] { font:inherit; font-size:22px; border:none; background:none; color:var(--texto); }
  input[type=time]:disabled { color:#c9bdb6; }
  .interruptor { position:relative; width:51px; height:31px; }
  .interruptor input { opacity:0; width:0; height:0; }
  .interruptor span { position:absolute; inset:0; background:#e3d9d2; border-radius:31px; transition:.2s; }
  .interruptor span::before { content:""; position:absolute; width:27px; height:27px; left:2px; top:2px;
                              background:#fff; border-radius:50%; transition:.2s; box-shadow:0 1px 3px rgba(0,0,0,.2); }
  .interruptor input:checked + span { background:var(--acento); }
  .interruptor input:checked + span::before { transform:translateX(20px); }
  button { width:100%; font:inherit; font-weight:600; padding:14px; border-radius:12px; border:none; margin-top:12px; }
  .principal { background:var(--acento); color:#fff; }
  .secundario { background:var(--fondo); color:var(--texto); border:1px solid var(--borde); }
  .aviso { min-height:22px; color:var(--suave); font-size:15px; text-align:center; margin-top:8px; }
</style>
</head>
<body>
  <h1>🐰 Kaira</h1>
  <p class="estado" id="estado">Conectando…</p>

  <div class="tarjeta">
    <h2>Horas de las pastillas</h2>
    <div id="horas"></div>
    <button class="principal" id="guardar">Guardar</button>
    <div class="aviso" id="aviso"></div>
  </div>

  <div class="tarjeta">
    <button class="secundario" id="ahora">Dar una pastilla ahora</button>
  </div>

<script>
const NOMBRES = { ESPERANDO:"esperando", PASTILLA:"dando una pastilla", ENFADADO:"enfadada",
                  PIPI:"haciendo pipí", BAILANDO:"bailando" };
const $ = id => document.getElementById(id);
let editando = false;

function aviso(texto) { $("aviso").textContent = texto; if (texto) setTimeout(() => $("aviso").textContent = "", 3000); }

async function api(ruta, datos) {
  const r = await fetch(ruta, datos === undefined ? {} :
    { method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(datos) });
  if (!r.ok) throw new Error((await r.json()).error || r.status);
  return r.json();
}

function pintarHorario(horario) {
  $("horas").innerHTML = "";
  horario.forEach((h, i) => {
    const fila = document.createElement("div");
    fila.className = "fila";
    fila.innerHTML = `<input type="time" value="${h.hora}" ${h.activa ? "" : "disabled"}>
      <label class="interruptor"><input type="checkbox" ${h.activa ? "checked" : ""}><span></span></label>`;
    const [hora, activa] = fila.querySelectorAll("input");
    activa.onchange = () => { hora.disabled = !activa.checked; editando = true; };
    hora.oninput = () => { editando = true; };
    $("horas").appendChild(fila);
  });
}

async function refrescar(primeraVez) {
  try {
    const e = await api("/api/estado");
    $("estado").textContent = `Kaira está ${NOMBRES[e.estado] || e.estado}` + (e.hora ? ` · ${e.hora}` : "");
    if (primeraVez || !editando) pintarHorario(e.horario);
  } catch (err) {
    $("estado").textContent = "No encuentro a Kaira. ¿Estás en la misma Wi-Fi?";
  }
}

$("guardar").onclick = async () => {
  const horario = [...$("horas").children].map(fila => {
    const [hora, activa] = fila.querySelectorAll("input");
    return { hora: hora.value || "00:00", activa: activa.checked };
  });
  try { await api("/api/horario", { horario }); editando = false; aviso("Guardado ✓"); refrescar(true); }
  catch (err) { aviso("No se pudo guardar: " + err.message); }
};

$("ahora").onclick = async () => {
  try { await api("/api/pastilla", {}); aviso("¡Ahí va una pastilla!"); }
  catch (err) { aviso("No se pudo: " + err.message); }
};

// Al abrir: pasar la hora del móvil a Kaira, y luego refrescar el estado cada 2 s
api("/api/hora", { epoch: Date.now() / 1000 }).catch(() => {}).finally(() => refrescar(true));
setInterval(() => refrescar(false), 2000);
</script>
</body>
</html>
"""
