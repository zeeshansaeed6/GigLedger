// Only these apps' notifications are ever read. NOTIFICATION_PACKAGES (comma list) replaces the default.
// shortcut: Rapido, Zepto and Blinkit partner package names are not confirmed yet, add them via
// NOTIFICATION_PACKAGES after checking a real phone (adb shell pm list packages).
const DEFAULT = [
  'in.swiggy.deliveryapp',
  'com.zomato.delivery',
  'com.ubercab.driver',
  'com.olacabs.oladriver',
];

export const allowedPackages = () =>
  new Set(
    (process.env.NOTIFICATION_PACKAGES?.split(',') ?? DEFAULT).map((p) => p.trim()).filter(Boolean),
  );
