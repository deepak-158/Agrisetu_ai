import { router } from 'expo-router';

import { useAuth } from '@/lib/auth';

import { Button, Card, Chips, H2, Muted } from './ui';

export function AccountCard() {
  const { user, logout, setLanguage } = useAuth();
  return (
    <Card>
      <H2>{user?.name}</H2>
      <Muted>{user?.email} · {user?.role}</Muted>
      <Chips label="Language / भाषा" options={['en', 'hi'] as const} value={user?.language} onChange={(l) => setLanguage(l)} format={(l) => (l === 'en' ? 'English' : 'हिंदी')} />
      <Button title="Report a problem" variant="ghost" icon="flag-outline" onPress={() => router.push('/complaint')} />
      <Button title="Logout" variant="danger" icon="log-out-outline" onPress={logout} />
    </Card>
  );
}
