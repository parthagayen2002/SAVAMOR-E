/**
 * This phone's Expo push token, for the server's generic backup push (installed builds only).
 * Expo Go has no push on Android (SDK 53+), so there it returns null and the phone relies on
 * its own scheduled summary. A build also needs an EAS project id (set up in Phase 6).
 */
import Constants, { ExecutionEnvironment } from 'expo-constants';
import * as Notifications from 'expo-notifications';
import { Platform } from 'react-native';

export async function pushRegistration(): Promise<{ token: string; platform: 'android' | 'ios' } | null> {
  if (Constants.executionEnvironment === ExecutionEnvironment.StoreClient) return null;
  const projectId = Constants.expoConfig?.extra?.eas?.projectId ?? Constants.easConfig?.projectId;
  if (!projectId) return null;
  try {
    if (!(await Notifications.getPermissionsAsync()).granted) return null;
    const { data } = await Notifications.getExpoPushTokenAsync({ projectId });
    return { token: data, platform: Platform.OS === 'ios' ? 'ios' : 'android' };
  } catch {
    return null;
  }
}
