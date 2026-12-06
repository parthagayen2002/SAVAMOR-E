/** Asks before something that can't be undone. confirm.web.ts is the browser's version:
 *  Alert.alert does nothing on web. */
import { Alert } from 'react-native';

export function confirmDestructive(title: string, message: string, action: string, onConfirm: () => void) {
  Alert.alert(title, message, [
    { text: 'Cancel', style: 'cancel' },
    { text: action, style: 'destructive', onPress: onConfirm },
  ]);
}
