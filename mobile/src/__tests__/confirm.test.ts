import { confirmDestructive } from '@/features/trips/confirm.web';

// Node's file tools, typed here only: the app's tsconfig has no Node types, on purpose.
type Entry = { name: string; isDirectory(): boolean };
const fs: {
  readdirSync(dir: string, options: { withFileTypes: true }): Entry[];
  readFileSync(file: string, encoding: 'utf8'): string;
} = jest.requireActual('fs');
const path: { join(...parts: string[]): string; relative(from: string, to: string): string } =
  jest.requireActual('path');
declare const __dirname: string;

const SRC = path.join(__dirname, '..');
// The one place allowed to call Alert.alert: the phone half of confirmDestructive.
const PHONE_CONFIRM = path.join(SRC, 'features', 'trips', 'confirm.ts');

function sourceFiles(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name);
    if (entry.isDirectory()) return entry.name === '__tests__' ? [] : sourceFiles(full);
    return /\.tsx?$/.test(entry.name) ? [full] : [];
  });
}

test('no screen asks with Alert.alert directly: it does nothing in the web app', () => {
  const offenders = sourceFiles(SRC)
    .filter((file) => file !== PHONE_CONFIRM && /Alert\.alert\(/.test(fs.readFileSync(file, 'utf8')))
    .map((file) => path.relative(SRC, file));
  expect(offenders).toEqual([]);
});

describe('confirmDestructive on the web', () => {
  const ask = jest.fn();
  beforeEach(() => {
    ask.mockReset();
    Object.defineProperty(globalThis, 'window', { configurable: true, value: { confirm: ask } });
  });

  test('runs the action when the person says OK', () => {
    ask.mockReturnValue(true);
    const onConfirm = jest.fn();
    confirmDestructive('Remove demo data?', 'Your real data stays.', 'Remove', onConfirm);
    expect(ask).toHaveBeenCalledWith('Remove demo data?\n\nYour real data stays.');
    expect(onConfirm).toHaveBeenCalledTimes(1);
  });

  test('does nothing when the person cancels', () => {
    ask.mockReturnValue(false);
    const onConfirm = jest.fn();
    confirmDestructive('Remove demo data?', 'Your real data stays.', 'Remove', onConfirm);
    expect(onConfirm).not.toHaveBeenCalled();
  });
});
