import * as DocumentPicker from 'expo-document-picker';

export type PickedFile = { name: string; content: string };

/** Web: the picker hands back the browser's own File, which can read itself as text. */
export async function pickTextFile(): Promise<PickedFile | null> {
  const result = await DocumentPicker.getDocumentAsync({ type: ['.csv', 'text/csv', 'text/plain'], base64: false });
  if (result.canceled || !result.assets?.length) return null;
  const asset = result.assets[0];
  if (!asset.file) return null;
  return { name: asset.name, content: await asset.file.text() };
}
