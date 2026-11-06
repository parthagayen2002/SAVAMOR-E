/**
 * Fredoka (rounded, cartoon-friendly, very legible). On phones every weight is its own font
 * file, so a weight class has to choose the *file*; asking for fontWeight 'bold' on a custom
 * font would make Android fake a bold instead.
 */
import {
  Fredoka_400Regular,
  Fredoka_500Medium,
  Fredoka_600SemiBold,
  Fredoka_700Bold,
} from '@expo-google-fonts/fredoka';

export const FONT_FILES = { Fredoka_400Regular, Fredoka_500Medium, Fredoka_600SemiBold, Fredoka_700Bold };

export const FONT = {
  regular: 'Fredoka_400Regular',
  medium: 'Fredoka_500Medium',
  semibold: 'Fredoka_600SemiBold',
  bold: 'Fredoka_700Bold',
} as const;

/** Font file for a NativeWind className: body text is Medium; weight classes pick heavier files. */
export function fontFor(className?: string): string {
  if (!className) return FONT.medium;
  if (/\bfont-(bold|extrabold|black)\b/.test(className)) return FONT.bold;
  if (/\bfont-semibold\b/.test(className)) return FONT.semibold;
  if (/\bfont-(normal|light|thin)\b/.test(className)) return FONT.regular;
  return FONT.medium;
}
