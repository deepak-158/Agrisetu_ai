import { Ionicons } from '@expo/vector-icons';
import { Link } from 'expo-router';
import { useState } from 'react';
import { KeyboardAvoidingView, Platform, Text, View } from 'react-native';

import { Button, C, Card, ErrorBox, Field, Muted, Screen } from '@/components/ui';
import { API_URL } from '@/lib/api';
import { useAuth } from '@/lib/auth';

const DEMO = [
  { label: 'Farmer demo', email: 'farmer@demo.in', password: 'Demo@1234' },
  { label: 'Landowner demo', email: 'owner@demo.in', password: 'Demo@1234' },
  { label: 'Admin demo', email: 'admin@agrisetu.in', password: 'Admin@12345' },
];

export default function Login() {
  const { login } = useAuth();
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const submit = async (e = email, p = password) => {
    setBusy(true);
    setError(null);
    try {
      await login(e.trim(), p);
    } catch (err: any) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : undefined} style={{ flex: 1 }}>
      <Screen>
        <View style={{ alignItems: 'center', marginTop: 40, marginBottom: 12, gap: 6 }}>
          <View style={{ backgroundColor: C.green, borderRadius: 28, padding: 16 }}><Ionicons name="leaf" size={42} color="#fff" /></View>
          <Text style={{ fontSize: 28, fontWeight: '800', color: C.green }}>AgriSetu AI</Text>
          <Muted style={{ textAlign: 'center' }}>Connecting landowners and farmers — with AI crop, yield, profit and fair-share planning</Muted>
        </View>
        <Card>
          <Field label="Email" value={email} onChangeText={setEmail} autoCapitalize="none" keyboardType="email-address" autoComplete="email" />
          <Field label="Password" value={password} onChangeText={setPassword} secureTextEntry autoComplete="password" />
          <ErrorBox error={error} />
          <Button title="Login" onPress={() => submit()} loading={busy} icon="log-in-outline" />
          <Link href="/register" style={{ color: C.green, textAlign: 'center', paddingVertical: 8, fontWeight: '600' }}>
            New here? Create an account
          </Link>
        </Card>
        <Card>
          <Muted>Try a demo account (seeded by the backend):</Muted>
          {DEMO.map((d) => <Button key={d.email} title={d.label} variant="secondary" onPress={() => submit(d.email, d.password)} />)}
        </Card>
        <Muted style={{ textAlign: 'center', fontSize: 11 }}>Server: {API_URL}</Muted>
      </Screen>
    </KeyboardAvoidingView>
  );
}
