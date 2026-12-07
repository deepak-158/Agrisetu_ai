import { useState } from 'react';

import { Button, Card, Chips, ErrorBox, Field, Muted, Screen } from '@/components/ui';
import { useAuth } from '@/lib/auth';

export default function Register() {
  const { register } = useAuth();
  const [f, setF] = useState({ name: '', email: '', phone: '', password: '' });
  const [role, setRole] = useState<'FARMER' | 'LANDOWNER'>('FARMER');
  const [language, setLanguage] = useState<'en' | 'hi'>('en');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });

  const submit = async () => {
    setBusy(true);
    setError(null);
    try {
      await register({ ...f, email: f.email.trim(), phone: f.phone || undefined, role, language });
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card>
        <Chips label="I am a" options={['FARMER', 'LANDOWNER'] as const} value={role} onChange={setRole}
          format={(r) => (r === 'FARMER' ? '🌾 Farmer (need land)' : '🏡 Landowner (have land)')} />
        <Field label="Full name" value={f.name} onChangeText={set('name')} />
        <Field label="Email" value={f.email} onChangeText={set('email')} autoCapitalize="none" keyboardType="email-address" />
        <Field label="Phone (optional)" value={f.phone} onChangeText={set('phone')} keyboardType="phone-pad"
          hint="Shared with the other party only after a lease request is accepted." />
        <Field label="Password" value={f.password} onChangeText={set('password')} secureTextEntry hint="At least 8 characters, letters and digits." />
        <Chips label="Language" options={['en', 'hi'] as const} value={language} onChange={setLanguage} format={(l) => (l === 'en' ? 'English' : 'हिंदी')} />
        <ErrorBox error={error} />
        <Button title="Create account" onPress={submit} loading={busy} />
        <Muted style={{ fontSize: 11 }}>Admin accounts are created by the platform, not by sign-up.</Muted>
      </Card>
    </Screen>
  );
}
