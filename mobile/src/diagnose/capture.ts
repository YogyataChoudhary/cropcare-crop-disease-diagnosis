// Capture (TDD 10.2, FR-A24, FR-A25): system camera or gallery, then resize to 1,280 px on the long side and
// re-encode as JPEG 85% with expo-image-manipulator. The manipulator loads the photo with its EXIF orientation
// applied, so the saved JPEG is upright and the long side is measured on the upright image. Location: the
// permission is asked once, before the camera opens; the fix is raced against 5 s and sent only inside the
// India bounding box the server accepts (Data Model 9.2).
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as ImagePicker from 'expo-image-picker';
import * as Location from 'expo-location';
import { getPosition, inIndia } from '../location';
import type { LocationState, Photo } from './flow';

export const LONG_SIDE = 1280;
export const JPEG_QUALITY = 0.85;

export type PickSource = 'camera' | 'gallery';
export type PickOutcome =
  | { kind: 'ok'; asset: ImagePicker.ImagePickerAsset }
  | { kind: 'canceled' }
  | { kind: 'denied' }
  | { kind: 'failed' };

export async function pickPhoto(source: PickSource): Promise<PickOutcome> {
  try {
    if (source === 'camera') {
      const perm = await ImagePicker.requestCameraPermissionsAsync();
      if (!perm.granted) return { kind: 'denied' };
    }
    const opts: ImagePicker.ImagePickerOptions = { mediaTypes: ['images'], quality: 1, exif: false };
    const res = source === 'camera'
      ? await ImagePicker.launchCameraAsync(opts)
      : await ImagePicker.launchImageLibraryAsync(opts);
    if (res.canceled || !res.assets?.length) return { kind: 'canceled' };
    return { kind: 'ok', asset: res.assets[0] };
  } catch {
    return { kind: 'failed' };
  }
}

/** Android may kill the activity while the camera is open; the picked photo is then delivered here. */
export async function pendingPhoto(): Promise<ImagePicker.ImagePickerAsset | null> {
  try {
    const r = await ImagePicker.getPendingResultAsync();
    if (r && 'assets' in r && !r.canceled && r.assets?.length) return r.assets[0];
  } catch {
    // not Android, or nothing pending
  }
  return null;
}

/** Long side 1,280 (never upscaled), JPEG 85%. */
export async function preparePhoto(uri: string): Promise<Photo> {
  const upright = await ImageManipulator.manipulate(uri).renderAsync();
  let ref = upright;
  const { width: w, height: h } = upright;
  if (Math.max(w, h) > LONG_SIDE) {
    const ctx = ImageManipulator.manipulate(upright);
    ctx.resize(w >= h ? { width: LONG_SIDE, height: null } : { width: null, height: LONG_SIDE });
    ref = await ctx.renderAsync();
  }
  const out = await ref.saveAsync({ compress: JPEG_QUALITY, format: SaveFormat.JPEG, base64: true });
  if (!out.base64) throw new Error('no image data');
  return { uri: out.uri, width: out.width, height: out.height, base64: out.base64 };
}

/** Ask for location permission (once; later calls return the saved answer without a prompt). */
export async function askLocationPermission(): Promise<boolean> {
  try {
    const p = await Location.requestForegroundPermissionsAsync();
    return p.status === 'granted';
  } catch {
    return false;
  }
}

export interface LocationResult { lat: number | null; lon: number | null; state: LocationState }

/** Position for the upload, after the permission was asked. 5 s budget (TDD 10.2). */
export async function uploadLocation(granted: boolean): Promise<LocationResult> {
  if (!granted) return { lat: null, lon: null, state: 'denied' };
  const pos = await getPosition(5000);
  if (pos.kind === 'denied') return { lat: null, lon: null, state: 'denied' };
  if (pos.kind !== 'ok') return { lat: null, lon: null, state: 'unavailable' };
  if (!inIndia(pos.lat, pos.lon)) return { lat: null, lon: null, state: 'outside' };
  return { lat: pos.lat, lon: pos.lon, state: 'attached' };
}
