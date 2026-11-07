/**
 * Savamore brand pieces: the "Rising S" logo (the S turns into an arrow going up, next to a
 * yellow coin: your savings grow), the "sava|more|" wordmark, the tagline block, the developer
 * credit and the Instagram contact pill. All strings come from src/constants/brand.ts.
 * The app icon, splash and favicon PNGs in assets/images are drawn from the same shapes.
 */
import { Camera } from 'lucide-react-native';
import { useCallback } from 'react';
import { View } from 'react-native';
import Svg, { Circle, ClipPath, Defs, G, Path, Rect } from 'react-native-svg';

import { PressableScale } from '@/components/motion';
import { Text } from '@/components/Text';
import { useToast } from '@/components/ui/Toast';
import { APP_NAME, DEVELOPER_CREDIT, INSTAGRAM_HANDLE, TAGLINE } from '@/constants/brand';
import { openInstagram } from '@/lib/instagram';
import { useTheme } from '@/theme/ThemeProvider';

/** Fixed brand colours: the logo looks the same in both themes, like an app icon. */
const BRAND = { ink: '#1E1B2E', mint: '#4FE3B4', sun: '#FFD84D', cream: '#FFF8EC' };

/** The S, drawn as one thick stroke, and its arrowhead (viewBox 0 0 104 104). */
const S_PATH = 'M30 64 C30 77 44 82 55 78 C67 74 69 61 58 55 L41 47 C30 42 30 30 39 25 C47 21 57 21 66 19';
const S_HEAD = 'M60.5 9.5 L81 13.5 L67.5 29 Z';

const VARIANTS = {
  mint: { badge: BRAND.mint, s: BRAND.ink, coin: BRAND.sun },
  cream: { badge: BRAND.cream, s: BRAND.ink, coin: BRAND.mint },
  ink: { badge: BRAND.ink, s: BRAND.mint, coin: BRAND.sun },
} as const;

/** Same id in every logo: each copy defines the identical clip, so sharing it is harmless. */
const CLIP_ID = 'savamoreBadgeClip';

export type LogoVariant = keyof typeof VARIANTS;

export function Logo({ size = 64, variant = 'mint' }: { size?: number; variant?: LogoVariant }) {
  const c = VARIANTS[variant];
  return (
    <View accessible accessibilityRole="image" accessibilityLabel={`${APP_NAME} logo`}>
      <Svg width={size} height={size} viewBox="0 0 104 104">
        <Defs>
          <ClipPath id={CLIP_ID}>
            <Rect x={3} y={3} width={92} height={92} rx={28} />
          </ClipPath>
        </Defs>
        {/* hard sticker shadow, then the badge */}
        <Rect x={9} y={9} width={92} height={92} rx={28} fill={BRAND.ink} />
        <Rect x={3} y={3} width={92} height={92} rx={28} fill={c.badge} />
        {/* the coin peeking in from the corner */}
        <G clipPath={`url(#${CLIP_ID})`}>
          <Circle cx={84} cy={86} r={31} fill={c.coin} stroke={BRAND.ink} strokeWidth={4} />
        </G>
        {/* the rising S */}
        <Path d={S_PATH} fill="none" stroke={c.s} strokeWidth={11} strokeLinecap="round" strokeLinejoin="round" />
        <Path d={S_HEAD} fill={c.s} stroke={c.s} strokeWidth={4} strokeLinejoin="round" />
        <Rect x={3} y={3} width={92} height={92} rx={28} fill="none" stroke={BRAND.ink} strokeWidth={4} />
      </Svg>
    </View>
  );
}

/** "sava" in ink, then "more" on a mint sticker with an outline and a hard shadow. */
export function Wordmark({ size = 40 }: { size?: number }) {
  const { colors } = useTheme();
  const name = APP_NAME.toLowerCase();
  const split = name.endsWith('more') ? name.length - 4 : name.length;
  const lineHeight = Math.round(size * 1.15);
  const border = Math.max(2, Math.round(size * 0.07));
  const shadow = Math.max(2, Math.round(size * 0.09));
  return (
    <View accessible accessibilityRole="header" accessibilityLabel={APP_NAME} className="flex-row items-center">
      <Text className="font-bold text-ink" style={{ fontSize: size, lineHeight }}>
        {name.slice(0, split)}
      </Text>
      {split < name.length && (
        <View
          style={{
            marginLeft: Math.round(size * 0.14),
            paddingHorizontal: Math.round(size * 0.2),
            borderRadius: Math.round(size * 0.3),
            borderWidth: border,
            borderColor: colors.outline,
            backgroundColor: BRAND.mint,
            boxShadow: `${shadow}px ${shadow}px 0px ${colors.outline}`,
          }}>
          <Text className="font-bold" style={{ fontSize: size, lineHeight, color: BRAND.ink }}>
            {name.slice(split)}
          </Text>
        </View>
      )}
    </View>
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
