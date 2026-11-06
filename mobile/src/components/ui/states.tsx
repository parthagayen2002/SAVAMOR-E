import { useEffect } from 'react';
import { View } from 'react-native';
import Animated, {
  useAnimatedStyle,
  useSharedValue,
  withRepeat,
  withTiming,
} from 'react-native-reanimated';

import { ApiError } from '@/api/client';

import { Button } from './primitives';
import { Text } from '@/components/Text';

/** Pulsing placeholder block while data loads. */
export function Skeleton({ height = 16, width = '100%', className = '' }: {
  height?: number;
  width?: number | `${number}%`;
  className?: string;
}) {
  const opacity = useSharedValue(0.45);
  useEffect(() => {
    opacity.value = withRepeat(withTiming(0.9, { duration: 700 }), -1, true);
  }, [opacity]);
  const style = useAnimatedStyle(() => ({ opacity: opacity.value }));
  return (
    <Animated.View
      accessibilityElementsHidden
      importantForAccessibility="no-hide-descendants"
      className={`rounded-lg bg-raised ${className}`}
      style={[{ height, width }, style]}
    />
  );
}

export function EmptyState({
  icon,
  title,
  body,
  action,
}: {
  icon?: React.ReactNode;
  title: string;
  body?: string;
  action?: { label: string; onPress: () => void };
}) {
  return (
    <View className="items-center px-6 py-12">
      {icon && <View className="mb-4 rounded-full bg-raised p-4">{icon}</View>}
      <Text className="text-center text-lg font-semibold text-ink">{title}</Text>
      {body && <Text className="mt-2 text-center text-[15px] leading-5 text-muted">{body}</Text>}
      {action && <Button title={action.label} onPress={action.onPress} className="mt-6" />}
    </View>
  );
}

export function errorMessage(error: unknown): string {
  if (error instanceof ApiError) return error.friendly;
  return 'Something went wrong. Please try again.';
}

export function ErrorState({ error, onRetry }: { error: unknown; onRetry?: () => void }) {
  return (
    <View className="items-center px-6 py-12">
      <Text className="text-center text-lg font-semibold text-ink">Couldn&apos;t load this</Text>
      <Text className="mt-2 text-center text-[15px] leading-5 text-muted">{errorMessage(error)}</Text>
      {onRetry && <Button title="Try again" variant="secondary" onPress={onRetry} className="mt-6" />}
    </View>
  );
}
