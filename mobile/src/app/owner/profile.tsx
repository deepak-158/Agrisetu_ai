import { useEffect, useState } from 'react';

import { AccountCard } from '@/components/AccountCard';
import { Button, Card, ErrorBox, Field, H2, Note, Screen } from '@/components/ui';
import { api } from '@/lib/api';

export default function OwnerProfile() {
  const [f, setF] = useState({ address: '', city: '', bio: '' });
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  useEffect(() => {
    api<any>('/api/profile/owner').then((d) => setF({ address: d.address || '', city: d.city || '', bio: d.bio || '' }))
      .catch((e) => setError(e.message));
  }, []);
  const save = async () => {
    setError(null);
    try {
      await api('/api/profile/owner', { method: 'PUT', body: f });
      setMsg('Saved');
    } catch (e: any) { setError(e.message); }
  };
  return (
    <Screen>
      <AccountCard />
      <Card>
        <H2>Landowner details</H2>
        <Field label="City" value={f.city} onChangeText={(v) => setF({ ...f, city: v })} />
        <Field label="Address (private)" value={f.address} onChangeText={(v) => setF({ ...f, address: v })} multiline />
        <Field label="About you" value={f.bio} onChangeText={(v) => setF({ ...f, bio: v })} multiline />
        <ErrorBox error={error} />
        {msg && <Note tone="green">{msg}</Note>}
        <Button title="Save" onPress={save} />
      </Card>
    </Screen>
  );
}
