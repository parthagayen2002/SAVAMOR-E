import { ChevronRight } from 'lucide-react-native';
import { useState } from 'react';
import { ScrollView, View } from 'react-native';

import { useCategories } from '@/api/queries';
import { Art } from '@/components/Art';
import { PressableScale, Swing } from '@/components/motion';
import { Text } from '@/components/Text';
import { Chip } from '@/components/ui/primitives';
import { categoryVisual } from '@/lib/visuals';
import { useTheme } from '@/theme/ThemeProvider';

/** The chosen category as a pill; tap it to open a row of category chips. */
export function CategoryPicker({
  value,
  name,
  hint,
  onChange,
  disabled,
}: {
  value: string | null;
  name: string | null;
  hint: string | null;
  onChange: (id: string, name: string) => void;
  disabled?: boolean;
}) {
  const { colors } = useTheme();
  const categories = useCategories();
  const [open, setOpen] = useState(false);
  const label = name ?? 'Pick a category';

  return (
    <View>
      <PressableScale
        disabled={disabled}
        onPress={() => setOpen((o) => !o)}
        scaleTo={0.96}
        accessibilityRole="button"
        accessibilityLabel={`Category: ${label}. Change`}
        accessibilityState={{ expanded: open }}
        className={`min-h-[40px] flex-row items-center gap-2 self-start rounded-full border-2 px-2 py-1 ${
          value ? 'border-outline bg-raised' : 'border-dashed border-outline bg-bg'
        }`}>
        <Art visual={categoryVisual(name)} size={26} />
        <Text className="text-sm font-bold text-ink">{label}</Text>
        {hint && value && <Text className="text-xs text-muted">· {hint}</Text>}
        {!disabled && (
          <Swing open={open}>
            <ChevronRight size={14} color={colors.muted} />
          </Swing>
        )}
      </PressableScale>
      {open && (
        <ScrollView horizontal showsHorizontalScrollIndicator={false} contentContainerClassName="mt-2 gap-2 pr-2">
          {(categories.data ?? []).map((c) => (
            <Chip
              key={c.id}
              label={c.name}
              selected={c.id === value}
              icon={<Art visual={categoryVisual(c.name, c.icon)} size={22} />}
              onPress={() => {
                onChange(c.id, c.name);
                setOpen(false);
              }}
            />
          ))}
        </ScrollView>
      )}
    </View>
  );
}
