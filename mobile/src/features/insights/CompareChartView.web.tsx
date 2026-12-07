import { WithSkiaWeb } from '@shopify/react-native-skia/lib/module/web';
import type { ComponentType } from 'react';

import type { Compare } from '@/api/types';
import { Skeleton } from '@/components/ui/states';

import { locateSkiaFile } from './skiaWeb';

/**
 * Web: Skia draws with CanvasKit (WebAssembly), which must load before any chart module runs.
 * The chart is imported lazily after `/canvaskit.wasm` (copied to public/ on npm install) loads.
 */
type Props = { data: Compare };

export function CompareChartView({ data }: Props) {
  return (
    <WithSkiaWeb<Props>
      opts={{ locateFile: locateSkiaFile }}
      getComponent={async () => {
        const { CompareChart } = await import('./CompareChart');
        return { default: CompareChart as ComponentType<Props> };
      }}
      fallback={<Skeleton height={200} />}
      componentProps={{ data }}
    />
  );
}
