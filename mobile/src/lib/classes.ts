/**
 * Splits NativeWind classes that position an element among its siblings (flex-1, margins,
 * self-*, widths) from the ones that style it, so the outer wrapper can take the layout ones.
 */
export function splitLayoutClasses(className = ''): { layout: string; look: string } {
  const layout: string[] = [];
  const look: string[] = [];
  for (const c of className.split(/\s+/).filter(Boolean)) {
    (/^-?(flex-1|flex-none|grow|shrink-0|self-|basis-|w-|m[trblxy]?-)/.test(c) ? layout : look).push(c);
  }
  return { layout: layout.join(' '), look: look.join(' ') };
}
