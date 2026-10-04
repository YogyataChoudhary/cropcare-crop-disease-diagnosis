// Root layout (TDD 10.1): fonts (Design System 3.1), ServerProvider, LangProvider, AuthProvider, and the
// root stack. Login/register are reachable only signed out; the (app) group only signed in
// (Stack.Protected). server and language stay reachable from Settings (FR-A06, FR-A80).
import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { useFonts } from 'expo-font';
import { StatusBar } from 'expo-status-bar';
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
import { AuthProvider, useAuth } from '@/src/auth';
import { LangProvider, useI18n } from '@/src/i18n';
import { ServerProvider, useServer } from '@/src/server';
import { color } from '@/src/theme';

SplashScreen.preventAutoHideAsync().catch(() => {});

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
  return (
    <ServerProvider>
      <LangProvider>
        <AuthProvider>
          <StatusBar style="dark" />
          <RootStack fontsReady={loaded || !!error} />
        </AuthProvider>
      </LangProvider>
    </ServerProvider>
  );
}

function RootStack({ fontsReady }: { fontsReady: boolean }) {
  const server = useServer();
  const i18n = useI18n();
  const { status } = useAuth();
  const ready = fontsReady && server.ready && i18n.ready && status !== 'loading';

  useEffect(() => {
    if (ready) SplashScreen.hideAsync().catch(() => {});
  }, [ready]);

  if (!ready) return null;
  const signedIn = status === 'signedIn';
  return (
    <Stack screenOptions={{ headerShown: false, contentStyle: { backgroundColor: color.ground } }}>
      <Stack.Screen name="index" />
      <Stack.Screen name="server" />
      <Stack.Screen name="language" />
      <Stack.Protected guard={!signedIn}>
        <Stack.Screen name="login" />
        <Stack.Screen name="register" />
      </Stack.Protected>
      <Stack.Protected guard={signedIn}>
        <Stack.Screen name="(app)" />
      </Stack.Protected>
    </Stack>
  );
}
