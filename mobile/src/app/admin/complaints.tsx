import { useState } from 'react';

import { Badge, Button, Card, Empty, ErrorBox, Field, H2, Loader, Muted, Row, Screen, statusTone } from '@/components/ui';
import { api } from '@/lib/api';
import { useApi } from '@/lib/useApi';

export default function AdminComplaints() {
  const { data, error, loading, reload } = useApi(() => api<any[]>('/api/admin/complaints'));
  const [text, setText] = useState<Record<number, string>>({});
  const [err, setErr] = useState<string | null>(null);
  const resolve = async (id: number) => {
    try { await api(`/api/admin/complaints/${id}`, { method: 'PATCH', query: { resolution: text[id] || 'Resolved' } }); reload(); }
    catch (e: any) { setErr(e.message); }
  };
  return (
    <Screen>
      <ErrorBox error={error || err} />
      {loading && !data ? <Loader /> : null}
      {data?.map((c) => (
        <Card key={c.id}>
          <Row style={{ justifyContent: 'space-between' }}><H2>{c.subject}</H2><Badge text={c.status} tone={statusTone(c.status)} /></Row>
          <Muted>{c.body}</Muted>
          <Muted style={{ fontSize: 11 }}>User #{c.user_id} · {new Date(c.created_at).toLocaleString()}</Muted>
          {c.status === 'OPEN' ? (<>
            <Field label="Resolution" value={text[c.id] || ''} onChangeText={(v) => setText({ ...text, [c.id]: v })} />
            <Button title="Mark resolved" variant="secondary" onPress={() => resolve(c.id)} />
          </>) : <Muted>Resolution: {c.resolution}</Muted>}
        </Card>
      ))}
      {data?.length === 0 && <Empty icon="happy-outline" title="No complaints" />}
    </Screen>
  );
}
