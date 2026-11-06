import { splitLayoutClasses } from '@/lib/classes';

it('moves positioning classes to the wrapper and keeps the look on the pressable', () => {
  expect(splitLayoutClasses('flex-1 mt-6 min-h-[52px] rounded-xl bg-mint px-5')).toEqual({
    layout: 'flex-1 mt-6',
    look: 'min-h-[52px] rounded-xl bg-mint px-5',
  });
});

it('recognises margins, self-alignment, widths and negative margins', () => {
  expect(splitLayoutClasses('mx-2 -mt-1 self-start w-16 h-16 basis-1/3').layout).toBe('mx-2 -mt-1 self-start w-16 basis-1/3');
});

it('does not mistake look classes that merely start with m or w', () => {
  const { layout, look } = splitLayoutClasses('min-w-0 max-h-[56px] min-h-[44px] mb-0');
  expect(layout).toBe('mb-0');
  expect(look).toBe('min-w-0 max-h-[56px] min-h-[44px]');
});

it('handles empty and undefined', () => {
  expect(splitLayoutClasses()).toEqual({ layout: '', look: '' });
  expect(splitLayoutClasses('  ')).toEqual({ layout: '', look: '' });
});
