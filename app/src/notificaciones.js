// Avisos en el iPhone a la hora de cada toma (notificaciones locales: no hace falta internet)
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

// Borra los avisos anteriores y programa uno diario por cada toma activa
export async function programarTomas(tomas) {
  await Notifications.cancelAllScheduledNotificationsAsync();
  for (const toma of tomas.filter((t) => t.activa)) {
    const [hour, minute] = toma.hora.split(":").map(Number);
    await Notifications.scheduleNotificationAsync({
      content: {
        title: "💊 Hora de tu pastilla",
        body: `${toma.nombre}${toma.dosis ? " · " + toma.dosis : ""}. Kaira te la está dando.`,
        sound: true,
      },
      trigger: { type: Notifications.SchedulableTriggerInputTypes.DAILY, hour, minute },
    });
  }
}
