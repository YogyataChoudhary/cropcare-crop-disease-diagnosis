// Signed-in stack. The (tabs) group is the base; every other file in app/(app)/ is pushed on top and is
// registered automatically, so feature screens are added WITHOUT editing this file:
//   diagnose/capture, diagnose/analysing, result/[id], advice/[id]     (diagnose + result screens)
//   history/[id], plot/new, plot/[id]                                  (history, plots, settings screens)
import { Stack } from 'expo-router';
import { color } from '@/src/theme';

export const unstable_settings = { initialRouteName: '(tabs)' };

export default function AppLayout() {
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.ground } }}>
      <Stack.Screen name="(tabs)" />
    </Stack>
  );
}
