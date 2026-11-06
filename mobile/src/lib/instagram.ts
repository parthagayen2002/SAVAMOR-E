import { Linking } from 'react-native';

import { INSTAGRAM_URL } from '@/constants/brand';

/**
 * Opens the developer's Instagram profile. Android hands an instagram.com link to the Instagram
 * app when it's installed, otherwise to the browser. Resolves false if nothing could open it.
 */
export async function openInstagram(open: (url: string) => Promise<unknown> = Linking.openURL): Promise<boolean> {
  try {
    await open(INSTAGRAM_URL);
    return true;
  } catch {
    return false;
  }
}
