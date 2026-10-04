// TabBar (Design System 6): 4 tabs, height 72 (item 58), fill `surface`, top border `lineInsideCard`;
// active tab icon and label `accentDeep` with a 4 px `accent` pill above the icon; inactive `inkMuted`.
// Used as the `tabBar` of the (tabs) layout; label = options.title, icon = options.tabBarIcon.
import type { BottomTabBarProps } from 'expo-router/js-tabs';
import { Pressable, StyleSheet, View } from 'react-native';
import { color, icon, line, radius, target } from '../theme';
import { Text } from './Text';

export function TabBar({ state, descriptors, navigation, insets }: BottomTabBarProps) {
  return (
    <View style={[styles.bar, { paddingBottom: Math.max(insets.bottom, 7) }]} accessibilityRole="tablist">
      {state.routes.map((route, index) => {
        const { options } = descriptors[route.key];
        const focused = state.index === index;
        const tint = focused ? color.accentDeep : color.inkMuted;
        const label = options.title ?? route.name;
        const onPress = () => {
          const event = navigation.emit({ type: 'tabPress', target: route.key, canPreventDefault: true });
          if (!focused && !event.defaultPrevented) navigation.navigate(route.name, route.params);
        };
        return (
          <Pressable
            key={route.key}
            onPress={onPress}
            onLongPress={() => navigation.emit({ type: 'tabLongPress', target: route.key })}
            accessibilityRole="tab"
            accessibilityState={{ selected: focused }}
            accessibilityLabel={label}
            testID={`tab-${route.name}`}
            style={styles.item}
          >
            <View style={[styles.pill, { backgroundColor: focused ? color.accent : 'transparent' }]} />
            {options.tabBarIcon?.({ focused, color: tint, size: icon.size })}
            <Text variant="micro" weight={600} color={tint} align="center" numberOfLines={2}>{label}</Text>
          </Pressable>
        );
      })}
    </View>
  );
}

const styles = StyleSheet.create({
  bar: {
    flexDirection: 'row', backgroundColor: color.surface, borderTopWidth: 1, borderTopColor: line.insideCard,
    minHeight: 72, paddingTop: 0, paddingHorizontal: 6,
  },
  item: { flex: 1, minHeight: target.tabItem, alignItems: 'center', justifyContent: 'flex-start', gap: 3, paddingHorizontal: 2 },
  pill: { width: 32, height: 4, borderRadius: radius.pill, marginBottom: 5 },
});
