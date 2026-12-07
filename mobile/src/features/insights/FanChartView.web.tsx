import { WithSkiaWeb } from '@shopify/react-native-skia/lib/module/web';
import type { ComponentType } from 'react';

import type { Forecast } from '@/api/types';
import { Skeleton } from '@/components/ui/states';

import { locateSkiaFile } from './skiaWeb';

/** Web: load CanvasKit first, then the chart module (see CompareChartView.web.tsx). */
type Props = { data: Forecast };

export function FanChartView({ data }: Props) {
  return (
    <WithSkiaWeb<Props>
      opts={{ locateFile: locateSkiaFile }}
      getComponent={async () => {
        const { FanChart } = await import('./FanChart');
        return { default: FanChart as ComponentType<Props> };
      }}
      fallback={<Skeleton height={200} />}
      componentProps={{ data }}
    />
  );
}
