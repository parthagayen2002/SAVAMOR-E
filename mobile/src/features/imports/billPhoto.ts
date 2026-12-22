/**
 * Phone build: reading a bill photo works only in the web app for now (billPhoto.web.ts), so the
 * Import screen hides the bill card here.
 */
export type BillPhotoSource = 'camera' | 'gallery';
export type ReadingStage = { stage: 'preparing' | 'reading'; progress: number };

export function billPhotoSupported(): boolean {
  return false;
}

export async function pickBillPhoto(_source: BillPhotoSource): Promise<Blob | null> {
  return null;
}

export async function readBillPhoto(_photo: Blob, _onStage?: (stage: ReadingStage) => void): Promise<string> {
  throw new Error('Reading bill photos works only in the web app.');
}
