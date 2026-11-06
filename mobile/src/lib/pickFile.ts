import * as DocumentPicker from 'expo-document-picker';
import { File } from 'expo-file-system';

export type PickedFile = { name: string; content: string };

/**
 * Phone: pick a statement file and read it as text. The picker copies it into the app's cache
 * first (SDK 58 docs), so expo-file-system can read it straight away. Web: pickFile.web.ts.
 */
export async function pickTextFile(): Promise<PickedFile | null> {
  const result = await DocumentPicker.getDocumentAsync({
    type: ['text/csv', 'text/comma-separated-values', 'text/plain', 'application/vnd.ms-excel', '*/*'],
    copyToCacheDirectory: true,
  });
  if (result.canceled || !result.assets?.length) return null;
  const asset = result.assets[0];
  return { name: asset.name, content: await new File(asset.uri).text() };
}
