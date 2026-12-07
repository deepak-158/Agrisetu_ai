import { Stack } from 'expo-router';
import * as SplashScreen from 'expo-splash-screen';
import { StatusBar } from 'expo-status-bar';
import { useEffect } from 'react';
import { SafeAreaProvider } from 'react-native-safe-area-context';

import { C } from '@/components/ui';
import { AuthProvider, useAuth } from '@/lib/auth';

SplashScreen.preventAutoHideAsync();

function RootNavigator() {
  const { user, loading } = useAuth();
  useEffect(() => { if (!loading) SplashScreen.hideAsync(); }, [loading]);
  if (loading) return null;
  const role = user?.role;
  return (
    <Stack screenOptions={{ headerStyle: { backgroundColor: C.green }, headerTintColor: '#fff', headerTitleStyle: { fontWeight: '700' },
      contentStyle: { backgroundColor: C.bg } }}>
      <Stack.Screen name="index" options={{ headerShown: false }} />
      <Stack.Protected guard={!user}>
        <Stack.Screen name="login" options={{ headerShown: false }} />
        <Stack.Screen name="register" options={{ title: 'Create account' }} />
      </Stack.Protected>
      <Stack.Protected guard={role === 'FARMER'}>
        <Stack.Screen name="farmer" options={{ headerShown: false }} />
      </Stack.Protected>
      <Stack.Protected guard={role === 'LANDOWNER'}>
        <Stack.Screen name="owner" options={{ headerShown: false }} />
        <Stack.Screen name="land-form" options={{ title: 'Land listing' }} />
      </Stack.Protected>
      <Stack.Protected guard={role === 'ADMIN'}>
        <Stack.Screen name="admin" options={{ headerShown: false }} />
      </Stack.Protected>
      <Stack.Protected guard={!!user}>
        <Stack.Screen name="land/[id]" options={{ title: 'Land details' }} />
        <Stack.Screen name="plan" options={{ title: 'AI farm plan' }} />
        <Stack.Screen name="request/[id]" options={{ title: 'Lease request' }} />
        <Stack.Screen name="agreement/[id]" options={{ title: 'Agreement' }} />
        <Stack.Screen name="notifications" options={{ title: 'Notifications' }} />
        <Stack.Screen name="complaint" options={{ title: 'Report a problem' }} />
      </Stack.Protected>
    </Stack>
  );
}

export default function RootLayout() {
  return (
    <SafeAreaProvider>
      <AuthProvider>
        <StatusBar style="light" />
        <RootNavigator />
      </AuthProvider>
    </SafeAreaProvider>
  );
}
