/**
 * Work to do while still signed in, just before signing out (e.g. unregister this phone from
 * push). Each hook gets at most 2 seconds; failures never block signing out.
 */
type Hook = () => Promise<unknown>;
const hooks = new Set<Hook>();

export function onBeforeSignOut(hook: Hook): () => void {
  hooks.add(hook);
  return () => hooks.delete(hook);
}

export async function runBeforeSignOut(timeoutMs = 2_000): Promise<void> {
  const timeout = new Promise((resolve) => setTimeout(resolve, timeoutMs));
  await Promise.race([Promise.allSettled([...hooks].map((h) => h())), timeout]);
}
