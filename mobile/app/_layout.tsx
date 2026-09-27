import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { useFonts } from 'expo-font';
import { useEffect } from 'react';
import { Baloo2_500Medium } from '@expo-google-fonts/baloo-2/500Medium';
import { Baloo2_600SemiBold } from '@expo-google-fonts/baloo-2/600SemiBold';
import { Baloo2_700Bold } from '@expo-google-fonts/baloo-2/700Bold';
import { BalooTamma2_500Medium } from '@expo-google-fonts/baloo-tamma-2/500Medium';
import { BalooTamma2_600SemiBold } from '@expo-google-fonts/baloo-tamma-2/600SemiBold';
import { BalooTamma2_700Bold } from '@expo-google-fonts/baloo-tamma-2/700Bold';
import { NotoSans_400Regular } from '@expo-google-fonts/noto-sans/400Regular';
import { NotoSans_600SemiBold } from '@expo-google-fonts/noto-sans/600SemiBold';
import { NotoSans_700Bold } from '@expo-google-fonts/noto-sans/700Bold';
import { NotoSansDevanagari_400Regular } from '@expo-google-fonts/noto-sans-devanagari/400Regular';
import { NotoSansDevanagari_600SemiBold } from '@expo-google-fonts/noto-sans-devanagari/600SemiBold';
import { NotoSansDevanagari_700Bold } from '@expo-google-fonts/noto-sans-devanagari/700Bold';
import { NotoSansKannada_400Regular } from '@expo-google-fonts/noto-sans-kannada/400Regular';
import { NotoSansKannada_600SemiBold } from '@expo-google-fonts/noto-sans-kannada/600SemiBold';
import { NotoSansKannada_700Bold } from '@expo-google-fonts/noto-sans-kannada/700Bold';
import { NotoSansTamil_400Regular } from '@expo-google-fonts/noto-sans-tamil/400Regular';
import { NotoSansTamil_600SemiBold } from '@expo-google-fonts/noto-sans-tamil/600SemiBold';
import { NotoSansTamil_700Bold } from '@expo-google-fonts/noto-sans-tamil/700Bold';
import { color } from '@shared/tokens';

SplashScreen.preventAutoHideAsync();

// Every family name returned by headingFamily/bodyFamily in shared/tokens.ts.
const fonts = {
  Baloo2_500Medium, Baloo2_600SemiBold, Baloo2_700Bold,
  BalooTamma2_500Medium, BalooTamma2_600SemiBold, BalooTamma2_700Bold,
  NotoSans_400Regular, NotoSans_600SemiBold, NotoSans_700Bold,
  NotoSansDevanagari_400Regular, NotoSansDevanagari_600SemiBold, NotoSansDevanagari_700Bold,
  NotoSansKannada_400Regular, NotoSansKannada_600SemiBold, NotoSansKannada_700Bold,
  NotoSansTamil_400Regular, NotoSansTamil_600SemiBold, NotoSansTamil_700Bold,
};

export default function RootLayout() {
  const [loaded, error] = useFonts(fonts);

  useEffect(() => {
    if (loaded || error) SplashScreen.hideAsync();
  }, [loaded, error]);

  if (!loaded && !error) return null;

  return (
    <Stack
      screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.ground } }}
    />
  );
}
