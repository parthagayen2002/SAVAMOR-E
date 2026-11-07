// Dynamic config on top of app.json (Expo reads app.json first and passes it in as `config`).
//
// SAVAMORE_FREE_APPLE_TEAM=1 builds for a *free* Apple ID (the 7-day install from Xcode). Free
// "Personal Team" accounts can't sign the push-notification entitlement, so remote push is turned
// off for that build only. Local notifications (bill and wishlist reminders, the morning summary)
// are scheduled on the phone and keep working; the server's backup push needs a paid account.
module.exports = ({ config }) => {
  if (process.env.SAVAMORE_FREE_APPLE_TEAM !== '1') return config;
  return {
    ...config,
    plugins: (config.plugins ?? []).map((plugin) => {
      const name = Array.isArray(plugin) ? plugin[0] : plugin;
      if (name !== 'expo-notifications') return plugin;
      const options = Array.isArray(plugin) ? (plugin[1] ?? {}) : {};
      return ['expo-notifications', { ...options, enableRemoteNotifications: false }];
    }),
  };
};
