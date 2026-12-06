/** Web: Alert.alert is a no-op in react-native-web, so ask with the browser's confirm. */
export function confirmDestructive(title: string, message: string, _action: string, onConfirm: () => void) {
  if (window.confirm(`${title}\n\n${message}`)) onConfirm();
}
