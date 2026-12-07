// Dynamic config on top of app.json (Expo reads app.json first and passes it in as `config`).
//
// SAVAMORE_FREE_APPLE_TEAM=1 builds for a *free* Apple ID (the 7-day install from Xcode). Free
// "Personal Team" accounts can't sign the push-notification entitlement, so remote push is turned
// off for that build only. Local notifications (bill and wishlist reminders, the morning summary)
// are scheduled on the phone and keep working; the server's backup push needs a paid account.
//
// WEB_BASE_URL (set by scripts/build-web-pages.sh) builds the home-screen web app for GitHub
// Pages: a single-page site under the repo's sub-path, e.g. /SAVAMOR-E.
function withoutRemotePush(config) {
  return {
    ...config,
    plugins: (config.plugins ?? []).map((plugin) => {
      const name = Array.isArray(plugin) ? plugin[0] : plugin;
      if (name !== 'expo-notifications') return plugin;
      const options = Array.isArray(plugin) ? (plugin[1] ?? {}) : {};
      return ['expo-notifications', { ...options, enableRemoteNotifications: false }];
    }),
  };
}

function forGitHubPages(config, baseUrl) {
  return {
    ...config,
    web: { ...config.web, output: 'single' },
    experiments: { ...config.experiments, baseUrl },
  };
}

module.exports = ({ config }) => {
  let result = config;
  if (process.env.SAVAMORE_FREE_APPLE_TEAM === '1') result = withoutRemotePush(result);
  if (process.env.WEB_BASE_URL) result = forGitHubPages(result, process.env.WEB_BASE_URL);
  return result;
};
