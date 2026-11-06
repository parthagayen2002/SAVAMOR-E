import { Text as RNText, type TextProps } from 'react-native';

import { fontFor } from '@/theme/fonts';

/**
 * Drop-in replacement for React Native's Text that uses the Fredoka font file matching the
 * weight class (`font-bold` → Fredoka Bold). fontWeight is reset so Android doesn't fake-bold
 * the already-bold file. An explicit `style` still wins.
 */
export function Text({ className, style, ...rest }: TextProps & { className?: string }) {
  return <RNText className={className} style={[{ fontFamily: fontFor(className), fontWeight: 'normal' }, style]} {...rest} />;
}
