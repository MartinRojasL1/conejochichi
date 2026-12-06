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
// Solo borra los avisos de tomas.
export async function programarTomas(tomas) {
  await cancelarLosQueEmpiezanPor("toma-");
  for (const toma of tomas.filter((t) => t.activa)) {
    const [hour, minute] = toma.hora.split(":").map(Number);
    const que = `${toma.nombre}${toma.dosis ? " · " + toma.dosis : ""}`;
    await Notifications.scheduleNotificationAsync({
      identifier: `toma-${toma.id}-antes`,
      content: { title: "⏰ Pill time in 1 minute", body: `${que}. Conejochichi is getting it ready.`, sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, ...unMinutoAntes(toma.hora) },
    });
    await Notifications.scheduleNotificationAsync({
      identifier: `toma-${toma.id}`,
      content: { title: "💊 Time for your pill", body: `${que}. Conejochichi is giving it to you.`, sound: true },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour, minute },
    });
  }
}

// Versiones antiguas de la app programaban avisos de "pipí": borrarlos si quedó alguno
export async function borrarAvisosViejos() {
  await cancelarLosQueEmpiezanPor("pipi-");
}
