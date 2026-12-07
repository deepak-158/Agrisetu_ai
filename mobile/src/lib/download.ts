// Native: download with the auth header, then open the share sheet (save / WhatsApp / print).
import { File, Paths } from 'expo-file-system';
import * as Sharing from 'expo-sharing';

import { API_URL, getToken } from './api';

export async function downloadAndShare(path: string, filename: string) {
  const dest = new File(Paths.cache, filename);
  const file = await File.downloadFileAsync(`${API_URL}${path}`, dest, {
    headers: { Authorization: `Bearer ${getToken() ?? ''}` },
    idempotent: true,
  });
  if (await Sharing.isAvailableAsync()) await Sharing.shareAsync(file.uri, { mimeType: 'application/pdf' });
  return file.uri;
}
