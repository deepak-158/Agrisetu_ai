import { router } from 'expo-router';
import { View } from 'react-native';

import { Badge, Card, Empty, ErrorBox, H2, Loader, Muted, Row, Screen, statusTone } from '@/components/ui';
import { api } from '@/lib/api';
import { cropLabel } from '@/lib/store';
import { LeaseRequest } from '@/lib/types';
import { useApi } from '@/lib/useApi';

export default function OwnerRequests() {
  const { data, error, loading } = useApi(() => api<LeaseRequest[]>('/api/lease-requests'));
  const pending = data?.filter((r) => r.status === 'PENDING') || [];
  const other = data?.filter((r) => r.status !== 'PENDING') || [];
  const item = (r: LeaseRequest) => (
    <Card key={r.id} onPress={() => router.push({ pathname: '/request/[id]', params: { id: String(r.id) } })}>
      <Row style={{ justifyContent: 'space-between' }}>
        <View style={{ flex: 1 }}><H2>{r.farmer_name}</H2></View><Badge text={r.status} tone={statusTone(r.status)} />
      </Row>
      <Muted>{r.land_title} · {r.season} · {r.proposed_crop ? cropLabel(r.proposed_crop) : 'AI-chosen crop'}</Muted>
      <Muted>Farmer {r.proposed_farmer_share}% : you {100 - r.proposed_farmer_share}% · {r.settlement_mode.replace('_', ' ')}</Muted>
      {r.message ? <Muted>“{r.message}”</Muted> : null}
    </Card>
  );
  return (
    <Screen>
      <ErrorBox error={error} />
      {loading && !data ? <Loader /> : null}
      <H2>Waiting for your answer ({pending.length})</H2>
      {pending.map(item)}
      {data && !pending.length && <Empty icon="mail-open-outline" title="No pending requests" />}
      {other.length > 0 && <H2>History</H2>}
      {other.map(item)}
    </Screen>
  );
}
