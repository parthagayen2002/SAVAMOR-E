import { Server } from 'lucide-react-native';
import { useState } from 'react';
import { Pressable, View } from 'react-native';

import { getBaseUrl, getDefaultBaseUrl, setBaseUrl } from '@/api/client';
import { useTheme } from '@/theme/ThemeProvider';

import { Button, TextField } from './ui/primitives';
import { Text } from '@/components/Text';

/**
 * Lets the user point the app at their laptop's LAN address without rebuilding — handy when
 * testing on a phone with Expo Go and the Wi-Fi IP changes.
 */
export function ServerAddress() {
  const { colors } = useTheme();
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(getBaseUrl());
  const [current, setCurrent] = useState(getBaseUrl());
  const [error, setError] = useState<string | null>(null);

  if (!editing) {
    return (
      <Pressable
        accessibilityRole="button"
        accessibilityLabel={`Server ${current}. Tap to change`}
        onPress={() => setEditing(true)}
        className="min-h-[44px] flex-row items-center justify-center gap-2">
        <Server size={14} color={colors.faint} />
        <Text className="text-xs text-faint">{current}</Text>
      </Pressable>
    );
  }

  const save = async (url: string | null) => {
    if (url && !/^https?:\/\/[^\s/]+(:\d+)?$/.test(url.trim().replace(/\/+$/, ''))) {
      setError('Use a full address like http://192.168.1.20:8000');
      return;
    }
    await setBaseUrl(url);
    setCurrent(getBaseUrl());
    setValue(getBaseUrl());
    setError(null);
    setEditing(false);
  };

  return (
    <View className="mt-2">
      <TextField
        label="Server address"
        value={value}
        onChangeText={setValue}
        autoCapitalize="none"
        autoCorrect={false}
        keyboardType="url"
        error={error}
        hint={`Default: ${getDefaultBaseUrl()}`}
      />
      <View className="flex-row gap-2">
        <Button title="Reset" variant="secondary" className="flex-1" onPress={() => save(null)} />
        <Button title="Save" className="flex-1" onPress={() => save(value)} />
      </View>
    </View>
  );
}
