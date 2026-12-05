// Avisos en el móvil (notificaciones locales: no hace falta internet)
import * as Notifications from "expo-notifications";

// Mostrar el aviso también si la app está abierta
Notifications.setNotificationHandler({
  handleNotification: async () => ({
    shouldShowBanner: true,
    shouldShowList: true,
    shouldShowAlert: true,
    shouldPlaySound: true,
    shouldSetBadge: false,
  }),
});

export async function pedirPermiso() {
  const { status } = await Notifications.requestPermissionsAsync();
  return status === "granted";
}

async function cancelarLosQueEmpiezanPor(prefijo) {
  const programadas = await Notifications.getAllScheduledNotificationsAsync();
  await Promise.all(
    programadas
      .filter((n) => n.identifier?.startsWith(prefijo))
      .map((n) => Notifications.cancelScheduledNotificationAsync(n.identifier))
  );
}

// Un minuto antes de una hora "HH:MM" (las 00:00 → 23:59)
function unMinutoAntes(hora) {
  const [h, m] = hora.split(":").map(Number);
  const total = (h * 60 + m - 1 + 1440) % 1440;
  return { hour: Math.floor(total / 60), minute: total % 60 };
}

// Por cada toma activa, dos avisos diarios: 1 minuto antes y a la hora.
// Solo borra los avisos de tomas (no toca el aviso del pipí).
export async function programarTomas(tomas) {
  await cancelarLosQueEmpiezanPor("toma-");
  for (const toma of tomas.filter((t) => t.activa)) {
    const [hour, minute] = toma.hora.split(":").map(Number);
    const que = `${toma.nombre}${toma.dosis ? " · " + toma.dosis : ""}`;
    await Notifications.scheduleNotificationAsync({
      identifier: `toma-${toma.id}-antes`,
      content: { title: "⏰ En 1 minuto te toca tu pastilla", body: `${que}. Kaira ya la está preparando.`, sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, ...unMinutoAntes(toma.hora) },
    });
    await Notifications.scheduleNotificationAsync({
      identifier: `toma-${toma.id}`,
      content: { title: "💊 Hora de tu pastilla", body: `${que}. Kaira te la está dando.`, sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour, minute },
    });
  }
}

// Instagram abierta: programa el aviso "voy a hacer pipí" antes del límite.
// Se programa con tiempo, así llega aunque estés en Instagram con la app de Kaira cerrada.
let pipiProgramado = null; // `${inicio}-${limite}` del aviso que ya está programado

export async function vigilarPipi(movil) {
  if (!movil?.fuera) {
    if (pipiProgramado) {
      pipiProgramado = null;
      await cancelarLosQueEmpiezanPor("pipi-");
    }
    return;
  }
  const inicio = Math.round(Date.now() / 1000 - movil.segundos);
  const clave = `${Math.round(inicio / 5)}-${movil.limite}`; // ±5 s de margen entre lecturas
  if (clave === pipiProgramado) return;
  pipiProgramado = clave;
  await cancelarLosQueEmpiezanPor("pipi-");

  // Aviso 1 minuto antes; con límites cortos (demo de 30 s) avisa a mitad de tiempo
  const antes = Math.min(60, Math.round(movil.limite / 2));
  const queda = antes >= 60 ? "1 minuto" : `${antes} segundos`;
  const hastaAviso = movil.limite - antes - movil.segundos;
  const hastaPipi = movil.limite - movil.segundos;
  if (hastaAviso > 0) {
    await Notifications.scheduleNotificationAsync({
      identifier: "pipi-aviso",
      content: { title: "⚠️ ¡Voy a hacer pipí!", body: `Llevas mucho rato en Instagram. Ciérrala: te queda ${queda}. — Kaira 🐰`, sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL, seconds: Math.round(hastaAviso) },
    });
  }
  if (hastaPipi > 0) {
    await Notifications.scheduleNotificationAsync({
      identifier: "pipi-ya",
      content: { title: "💦 Kaira ha hecho pipí", body: "Te avisó… Cierra Instagram para que se calme.", sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.TIME_INTERVAL, seconds: Math.round(hastaPipi) },
    });
  }
}
