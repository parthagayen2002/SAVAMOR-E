/**
 * Savamore brand pieces: the logo (a coin sprouting a leaf: money that grows), the wordmark,
 * the tagline block, the developer credit and the Instagram contact pill.
 * All strings come from src/constants/brand.ts.
 */
import { Camera } from 'lucide-react-native';
import { useCallback } from 'react';
import { View } from 'react-native';
import Svg, { Circle, Path, Rect } from 'react-native-svg';

import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { useToast } from '@/components/ui/Toast';
import { APP_NAME, DEVELOPER_CREDIT, INSTAGRAM_HANDLE, TAGLINE } from '@/constants/brand';
import { openInstagram } from '@/lib/instagram';
import { useTheme } from '@/theme/ThemeProvider';

/** Fixed brand colours: the logo looks the same in both themes, like an app icon. */
const BRAND = { ink: '#1E1B2E', mint: '#4FE3B4', sun: '#FFD84D', leaf: '#FFFFFF', cream: '#FFF8EC' };

export function Logo({ size = 64, variant = 'mint' }: { size?: number; variant?: 'mint' | 'cream' }) {
  const fill = variant === 'mint' ? BRAND.mint : BRAND.cream;
  return (
    <View accessible accessibilityRole="image" accessibilityLabel={`${APP_NAME} logo`}>
      <Svg width={size} height={size} viewBox="0 0 104 104">
        {/* hard sticker shadow, then the badge */}
        <Rect x={9} y={9} width={92} height={92} rx={28} fill={BRAND.ink} />
        <Rect x={3} y={3} width={92} height={92} rx={28} fill={fill} stroke={BRAND.ink} strokeWidth={4} />
        {/* sprout */}
        <Path d="M49 34 V25" stroke={BRAND.ink} strokeWidth={4} strokeLinecap="round" />
        <Path d="M49 27 C52 17 62 12 72 14 C70 24 61 30 49 27 Z" fill={BRAND.leaf} stroke={BRAND.ink} strokeWidth={3.5} strokeLinejoin="round" />
        <Path d="M49 28 C45 20 37 17 29 19 C31 26 39 30 49 28 Z" fill={BRAND.leaf} stroke={BRAND.ink} strokeWidth={3.5} strokeLinejoin="round" />
        {/* coin with a plus: save more */}
        <Circle cx={49} cy={59} r={24} fill={BRAND.sun} stroke={BRAND.ink} strokeWidth={4} />
        <Path d="M49 48 V70 M38 59 H60" stroke={BRAND.ink} strokeWidth={5.5} strokeLinecap="round" />
      </Svg>
    </View>
  );
}

/** "Sava" in ink + "more" in readable mint. */
export function Wordmark({ size = 40 }: { size?: number }) {
  const split = APP_NAME.toLowerCase().endsWith('more') ? APP_NAME.length - 4 : APP_NAME.length;
  return (
    <Text
      accessibilityRole="header"
      accessibilityLabel={APP_NAME}
      className="font-bold text-ink"
      style={{ fontSize: size, lineHeight: Math.round(size * 1.2) }}>
      {APP_NAME.slice(0, split)}
      <Text className="font-bold text-accent" style={{ fontSize: size, lineHeight: Math.round(size * 1.2) }}>
        {APP_NAME.slice(split)}
      </Text>
    </Text>
  );
}

/** Fredoka 600, 16 px, muted ink, centred. */
export function Tagline({ className = '' }: { className?: string }) {
  return <Text className={`text-center text-[16px] font-semibold text-muted ${className}`}>{TAGLINE}</Text>;
}

/** Logo, wordmark and the tagline 8 px below it, centred. */
export function BrandHeader({ logoSize = 80, wordmarkSize = 40 }: { logoSize?: number; wordmarkSize?: number }) {
  return (
    <View className="items-center">
      <Logo size={logoSize} variant="mint" />
      <View className="mt-3">
        <Wordmark size={wordmarkSize} />
      </View>
      <Tagline className="mt-2" />
    </View>
  );
}

/** Opens Instagram, or shows a toast when nothing on the phone can open it. */
export function useOpenInstagram() {
  const toast = useToast();
  return useCallback(async () => {
    if (!(await openInstagram())) toast({ message: "Couldn't open Instagram", tone: 'error' });
  }, [toast]);
}

/** Small white pill: "Instagram · @p.p.g07". */
export function InstagramPill() {
  const { colors } = useTheme();
  const open = useOpenInstagram();
  return (
    <PressableScale
      onPress={open}
      scaleTo={0.95}
      sink={3}
      accessibilityRole="link"
      accessibilityLabel={`Message the developer on Instagram, @${INSTAGRAM_HANDLE}`}
      className="min-h-[44px] flex-row items-center gap-2 self-center rounded-full border-[3px] border-outline bg-surface px-4 py-2"
      style={{ boxShadow: `3px 3px 0px ${colors.outline}` }}>
      <Camera size={16} color={colors.ink} />
      <Text className="text-[14px] font-semibold text-ink">Instagram · @{INSTAGRAM_HANDLE}</Text>
    </PressableScale>
  );
}

/** "Developed by PPG" (Fredoka 500, 13 px, muted), optionally with the Instagram pill under it. */
export function DeveloperCredit({ withInstagram = false }: { withInstagram?: boolean }) {
  return (
    <View className="mt-8 items-center gap-3">
      <Text className="text-center text-[13px] font-medium text-muted">{DEVELOPER_CREDIT}</Text>
      {withInstagram && <InstagramPill />}
    </View>
  );
}

/** One small line for screen footers: "Developed by PPG · [camera] @p.p.g07" (the handle opens Instagram). */
export function CompactCredit() {
  const { colors } = useTheme();
  const open = useOpenInstagram();
  return (
    <View className="flex-row items-center justify-center gap-2 py-2">
      <Text className="text-[13px] font-medium text-muted">{DEVELOPER_CREDIT}</Text>
      <Text className="text-[13px] text-faint">·</Text>
      <PressableScale
        onPress={open}
        scaleTo={0.92}
        hitSlop={10}
        accessibilityRole="link"
        accessibilityLabel={`Message the developer on Instagram, @${INSTAGRAM_HANDLE}`}
        className="flex-row items-center gap-1 rounded-full border-2 border-outline bg-surface px-2 py-0.5">
        <Camera size={12} color={colors.ink} />
        <Text className="text-[12px] font-semibold text-ink">@{INSTAGRAM_HANDLE}</Text>
      </PressableScale>
    </View>
  );
}

/** Shown while the saved session is restored (after the native splash). */
export function BrandSplash() {
  return (
    <View className="flex-1 items-center justify-center bg-bg px-6">
      <BrandHeader logoSize={96} wordmarkSize={44} />
    </View>
  );
}
