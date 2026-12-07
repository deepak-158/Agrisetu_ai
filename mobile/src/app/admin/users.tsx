import { useState } from 'react';
import { View } from 'react-native';

import { Badge, Button, Card, Chips, ErrorBox, Field, H2, Loader, Muted, Row, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';

export default function AdminUsers() {
  const [role, setRole] = useState<string>('ALL');
  const [q, setQ] = useState('');
  const [err, setErr] = useState<string | null>(null);
  const { data, error, loading, reload } = useApi(() => api<any[]>('/api/admin/users',
    { query: { role: role === 'ALL' ? undefined : role, q: q || undefined } }), [role, q]);
  const toggle = async (u: any) => {
    try { await api(`/api/admin/users/${u.id}`, { method: 'PATCH', query: { is_active: !u.is_active } }); reload(); }
    catch (e: any) { setErr(e.message); }
  };
  return (
    <Screen>
      <Chips options={['ALL', 'FARMER', 'LANDOWNER', 'ADMIN'] as const} value={role as any} onChange={setRole} />
      <Field label="Search name / email" value={q} onChangeText={setQ} autoCapitalize="none" />
      <ErrorBox error={error || err} />
      {loading && !data ? <Loader /> : null}
      {data?.map((u) => (
        <Card key={u.id}>
          <Row style={{ justifyContent: 'space-between', gap: 8 }}>
            <View style={{ flex: 1 }}><H2>{u.name}</H2><Muted>{u.email} · {u.phone || '-'}</Muted></View>
            <Badge text={u.role} tone="grey" />
          </Row>
          <Row style={{ justifyContent: 'space-between' }}>
            <Badge text={u.is_active ? 'ACTIVE' : 'DEACTIVATED'} tone={u.is_active ? 'green' : 'red'} />
            {u.role !== 'ADMIN' && <Button title={u.is_active ? 'Deactivate' : 'Activate'} variant="ghost" onPress={() => toggle(u)} />}
          </Row>
        </Card>
      ))}
    </Screen>
  );
}
