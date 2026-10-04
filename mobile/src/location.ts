// GPS for "Use my location" (FR-A05, FR-A10) and the diagnosis upload (FR-A25, TDD 10.2):
// foreground permission, then getCurrentPositionAsync(Balanced) raced against a 5 s timer.
// Coordinates are rounded to 4 decimals (about 11 m, TDD 14).
import * as Location from 'expo-location';

export type PositionResult =
  | { kind: 'ok'; lat: number; lon: number }
  | { kind: 'denied' }
  | { kind: 'unavailable' };

const round4 = (x: number) => Math.round(x * 1e4) / 1e4;

/** India bounding box used by the server (Data Model 9.2): 6 to 38 N, 68 to 98 E. */
export function inIndia(lat: number, lon: number): boolean {
  return lat >= 6 && lat <= 38 && lon >= 68 && lon <= 98;
}

export async function getPosition(timeoutMs = 5000): Promise<PositionResult> {
  try {
    const perm = await Location.requestForegroundPermissionsAsync();
    if (perm.status !== 'granted') return { kind: 'denied' };
    const timer = new Promise<null>((resolve) => setTimeout(() => resolve(null), timeoutMs));
    let pos = await Promise.race([
      Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.Balanced }).catch(() => null),
      timer,
    ]);
    // Location services off or the accuracy prompt declined: a recent fix is good enough for a district.
    if (!pos) pos = await Location.getLastKnownPositionAsync({ maxAge: 30 * 60_000 }).catch(() => null);
    if (!pos) return { kind: 'unavailable' };
    return { kind: 'ok', lat: round4(pos.coords.latitude), lon: round4(pos.coords.longitude) };
  } catch {
    return { kind: 'unavailable' };
  }
}
