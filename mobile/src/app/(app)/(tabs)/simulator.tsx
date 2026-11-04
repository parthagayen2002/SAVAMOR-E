import { Calculator } from 'lucide-react-native';

import { Screen } from '@/components/Screen';
import { Card } from '@/components/ui/primitives';
import { EmptyState } from '@/components/ui/states';
import { useTheme } from '@/theme/ThemeProvider';

export default function SimulatorScreen() {
  const { colors } = useTheme();
  return (
    <Screen title="Simulator">
      <Card>
        <EmptyState
          icon={<Calculator color={colors.accent} size={26} />}
          title="“Can I afford it?” — coming in Phase 4"
          body="Enter a price and see how it changes today's safe amount, your savings goal and the earliest date it fits."
        />
      </Card>
    </Screen>
  );
}
