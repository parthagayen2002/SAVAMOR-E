import {
  Bus,
  CircleEllipsis,
  Clapperboard,
  GraduationCap,
  HeartPulse,
  Plane,
  Receipt,
  ShoppingBag,
  Tag,
  Utensils,
  type LucideIcon,
} from 'lucide-react-native';
import { View } from 'react-native';

import { useTheme } from '@/theme/ThemeProvider';

/** Backend stores lucide icon names (kebab-case) on categories. */
const ICONS: Record<string, LucideIcon> = {
  utensils: Utensils,
  bus: Bus,
  'shopping-bag': ShoppingBag,
  clapperboard: Clapperboard,
  'graduation-cap': GraduationCap,
  receipt: Receipt,
  'heart-pulse': HeartPulse,
  plane: Plane,
  'circle-ellipsis': CircleEllipsis,
};

export function CategoryIcon({ icon, size = 20, boxed = true }: { icon?: string | null; size?: number; boxed?: boolean }) {
  const { colors } = useTheme();
  const Icon = (icon && ICONS[icon]) || Tag;
  const glyph = <Icon size={size} color={colors.accent} strokeWidth={2} />;
  if (!boxed) return glyph;
  return <View className="h-10 w-10 items-center justify-center rounded-xl bg-accent/10">{glyph}</View>;
}
