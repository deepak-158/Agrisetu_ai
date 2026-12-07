import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Badge, Button, Card, Chips, ErrorBox, H2, Loader, Muted, Row, Screen, statusTone } from '@/components/ui';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';

export default function AdminLands() {
  const [status, setStatus] = useState<string>('ALL');
  const [err, setErr] = useState<string | null>(null);
  const { data, error, loading, reload } = useApi(() => api<any[]>('/api/admin/lands',
    { query: { status: status === 'ALL' ? undefined : status } }), [status]);
  const setLand = async (id: number, st: string) => {
    try { await api(`/api/admin/lands/${id}/status`, { method: 'PATCH', query: { status: st } }); reload(); }
    catch (e: any) { setErr(e.message); }
  };
  return (
    <Screen>
      <Chips options={['ALL', 'AVAILABLE', 'LEASED', 'INACTIVE', 'PENDING_REVIEW'] as const} value={status as any} onChange={setStatus} />
      <ErrorBox error={error || err} />
      {loading && !data ? <Loader /> : null}
      {data?.map((l) => (
        <Card key={l.id} onPress={() => router.push({ pathname: '/land/[id]', params: { id: String(l.id) } })}>
          <Row style={{ justifyContent: 'space-between', gap: 8 }}>
            <View style={{ flex: 1 }}><H2>{l.title}</H2></View><Badge text={l.status} tone={statusTone(l.status)} />
          </Row>
          <Muted>{l.owner} · {l.district}, {l.state} · {l.area_acres} acres</Muted>
          {l.status !== 'LEASED' && (
            <Row style={{ gap: 8 }}>
              {l.status !== 'AVAILABLE' && <Button title="Approve" variant="secondary" onPress={() => setLand(l.id, 'AVAILABLE')} />}
              {l.status !== 'INACTIVE' && <Button title="Hide" variant="ghost" onPress={() => setLand(l.id, 'INACTIVE')} />}
            </Row>
          )}
        </Card>
      ))}
    </Screen>
  );
}
