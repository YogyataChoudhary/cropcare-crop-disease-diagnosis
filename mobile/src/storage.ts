// Small persisted settings in expo-secure-store (the only storage module in TDD 4.2).
// Keys: alphanumeric, '.', '-', '_' only (SecureStore rule).
import * as SecureStore from 'expo-secure-store';

export const KEYS = {
  server: 'cropcare.server',
  lang: 'cropcare.lang',
  token: 'cropcare.token',
  user: 'cropcare.user',
} as const;

export async function getStored(key: string): Promise<string | null> {
  try {
    return await SecureStore.getItemAsync(key);
  } catch {
    return null;    // keystore unreadable (for example after a backup restore): treat as unset
  }
}

export async function setStored(key: string, value: string | null): Promise<void> {
  try {
    if (value === null) await SecureStore.deleteItemAsync(key);
    else await SecureStore.setItemAsync(key, value);
  } catch {
    // Not fatal: the value lives in memory for this session.
  }
}
