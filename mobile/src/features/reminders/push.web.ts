/** No push in the browser build. */
export async function pushRegistration(): Promise<{ token: string; platform: 'android' | 'ios' } | null> {
  return null;
}
