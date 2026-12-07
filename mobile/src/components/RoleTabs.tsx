import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { Tabs } from 'expo-router/js-tabs';
import { Pressable, View } from 'react-native';

import { C } from '@/components/ui';
import { useT } from '@/lib/i18n';

type Icon = keyof typeof Ionicons.glyphMap;

export function HeaderActions() {
  return (
    <View style={{ flexDirection: 'row', gap: 14, marginRight: 14 }}>
      <Pressable accessibilityLabel="Notifications" onPress={() => router.push('/notifications')}>
        <Ionicons name="notifications-outline" size={22} color="#fff" />
      </Pressable>
    </View>
  );
}

export function RoleTabs({ tabs }: { tabs: { name: string; title: string; icon: Icon }[] }) {
  const t = useT();
  return (
    <Tabs screenOptions={{
      headerStyle: { backgroundColor: C.green }, headerTintColor: '#fff', headerTitleStyle: { fontWeight: '700' },
      tabBarActiveTintColor: C.green, tabBarInactiveTintColor: C.muted, headerRight: () => <HeaderActions />,
    }}>
      {tabs.map((tab) => (
        <Tabs.Screen key={tab.name} name={tab.name} options={{
          title: t(tab.title),
          tabBarIcon: ({ color, size }) => <Ionicons name={tab.icon} size={size} color={color} />,
        }} />
      ))}
    </Tabs>
  );
}
