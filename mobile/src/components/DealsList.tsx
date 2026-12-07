import { router } from 'expo-router';
import { View } from 'react-native';

import { Badge, Card, Empty, ErrorBox, H2, Loader, Muted, Row, Screen, statusTone } from './ui';
import { api } from '@/lib/api';
import { cropLabel } from '@/lib/store';
import { Agreement, LeaseRequest } from '@/lib/types';
import { useApi } from '@/lib/useApi';

// Shared by farmer and owner "Deals" tabs.
export function DealsList({ showRequests = true }: { showRequests?: boolean }) {
  const reqs = useApi(() => api<LeaseRequest[]>('/api/lease-requests'));
  const ags = useApi(() => api<Agreement[]>('/api/agreements'));
  return (
    <Screen>
      <ErrorBox error={reqs.error || ags.error} />
      <H2>Agreements</H2>
      {ags.loading && !ags.data ? <Loader /> : null}
      {ags.data?.map((a) => (
        <Card key={a.id} onPress={() => router.push({ pathname: '/agreement/[id]', params: { id: String(a.id) } })}>
          <Row style={{ justifyContent: 'space-between' }}>
            <H2>#{a.id} · {cropLabel(a.crop)}</H2><Badge text={a.status} tone={statusTone(a.status)} />
          </Row>
          <Muted>{a.season} · {a.start_date} → {a.end_date} · farmer {a.farmer_share_pct}% · {a.settlement_mode.replace('_', ' ')}</Muted>
        </Card>
      ))}
      {ags.data?.length === 0 && <Muted>No agreements yet.</Muted>}
      {showRequests && (
        <View style={{ gap: 12 }}>
          <H2>Lease requests</H2>
          {reqs.data?.map((r) => (
            <Card key={r.id} onPress={() => router.push({ pathname: '/request/[id]', params: { id: String(r.id) } })}>
              <Row style={{ justifyContent: 'space-between' }}>
                <View style={{ flex: 1 }}><H2>{r.land_title}</H2></View><Badge text={r.status} tone={statusTone(r.status)} />
              </Row>
              <Muted>{r.farmer_name} · {r.season} · {cropLabel(r.proposed_crop) || 'AI crop'} · farmer {r.proposed_farmer_share}%</Muted>
            </Card>
          ))}
          {reqs.data?.length === 0 && <Empty icon="document-outline" title="No requests" text="Find a land and send a lease request." />}
        </View>
      )}
    </Screen>
  );
}
