// Tab bar (TDD 10.1, Design System 6 TabBar): Diagnose, History, Plots, Settings.
// Tab screens: diagnose.tsx (A5), history.tsx (A10), plots.tsx (A12), settings.tsx (A14).
import { Tabs } from 'expo-router/js-tabs';
import { Camera, History, LayoutGrid, Settings } from 'lucide-react-native';
import { TabBar } from '@/src/components';
import { useI18n } from '@/src/i18n';
import { color, icon } from '@/src/theme';

export default function TabsLayout() {
  const { t } = useI18n();
  return (
    <Tabs
      tabBar={(props) => <TabBar {...props} />}
      screenOptions={{ headerShown: false, sceneStyle: { backgroundColor: color.ground } }}
    >
      <Tabs.Screen
        name="diagnose"
        options={{ title: t('tab.diagnose'), tabBarIcon: ({ color: c }) => <Camera size={icon.size} color={c} strokeWidth={icon.stroke} /> }}
      />
      <Tabs.Screen
        name="history"
        options={{ title: t('tab.history'), tabBarIcon: ({ color: c }) => <History size={icon.size} color={c} strokeWidth={icon.stroke} /> }}
      />
      <Tabs.Screen
        name="plots"
        options={{ title: t('tab.plots'), tabBarIcon: ({ color: c }) => <LayoutGrid size={icon.size} color={c} strokeWidth={icon.stroke} /> }}
      />
      <Tabs.Screen
        name="settings"
        options={{ title: t('tab.settings'), tabBarIcon: ({ color: c }) => <Settings size={icon.size} color={c} strokeWidth={icon.stroke} /> }}
      />
    </Tabs>
  );
}
