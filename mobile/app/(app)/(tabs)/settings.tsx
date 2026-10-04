// RESERVED: A14 Settings (history/plots/settings agent). Placeholder with the account actions the
// foundation needs for testing (language, server address, log out); replace this file's content.
import { router } from 'expo-router';
import { Languages, LogOut, Server } from 'lucide-react-native';
import { Header, ListRow, Screen } from '@/src/components';
import { useAuth } from '@/src/auth';
import { LANG_NATIVE_NAME, useI18n } from '@/src/i18n';
import { useServer } from '@/src/server';
import { color, icon } from '@/src/theme';

export default function SettingsTab() {
  const { t, lang } = useI18n();
  const { user, logout } = useAuth();
  const { url } = useServer();
  return (
    <Screen edges={['top']}>
      <Header title={t('tab.settings')} label={user?.display_name} onBack={null} />
      <ListRow size="settings" title={LANG_NATIVE_NAME[lang]} trailing="chevron"
        leading={<Languages size={icon.size} color={color.ink} strokeWidth={icon.stroke} />}
        onPress={() => router.push('/language')} />
      <ListRow size="settings" title={url ?? ''} trailing="chevron"
        leading={<Server size={icon.size} color={color.ink} strokeWidth={icon.stroke} />}
        onPress={() => router.push('/server')} />
      <ListRow size="settings" title="Log out"
        leading={<LogOut size={icon.size} color={color.ink} strokeWidth={icon.stroke} />}
        onPress={() => { void logout(); }} />
    </Screen>
  );
}
