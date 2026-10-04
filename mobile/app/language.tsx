// A2 Language (FR-A02): 4 large tiles, each labelled in its own script; the choice applies at once to all
// text and is saved. Signed in (opened from Settings), the profile language is updated too.
import { router } from 'expo-router';
import { StyleSheet, View } from 'react-native';
import { Button, Header, Screen, Text, Tile } from '@/src/components';
import { useAuth } from '@/src/auth';
import { LANG_NATIVE_NAME, LANGS, useI18n } from '@/src/i18n';
import { color } from '@/src/theme';

export default function LanguageScreen() {
  const { t, lang, setLang } = useI18n();
  const { status, updateMe } = useAuth();
  const canGoBack = router.canGoBack();

  const pick = async (l: typeof lang) => {
    await setLang(l);
    if (status === 'signedIn') updateMe({ language: l }).catch(() => {});
  };
  const onContinue = async () => {
    await setLang(lang);                        // confirms the pre-selected (device) language too
    if (canGoBack) router.back();
    else router.replace('/');
  };

  return (
    <Screen footer={<Button label={t('common.continue')} onPress={onContinue} testID="language-continue" />}>
      <Header title={t('language.title')} onBack={canGoBack ? undefined : null} />
      <Text variant="body" color={color.inkSecondary}>{t('language.intro')}</Text>
      <View accessibilityRole="radiogroup" style={styles.tiles}>
        {LANGS.map((l) => (
          <Tile key={l} label={LANG_NATIVE_NAME[l]} labelLang={l} selected={l === lang} onPress={() => pick(l)}
            testID={`lang-${l}`} />
        ))}
      </View>
    </Screen>
  );
}

const styles = StyleSheet.create({ tiles: { gap: 12 } });
