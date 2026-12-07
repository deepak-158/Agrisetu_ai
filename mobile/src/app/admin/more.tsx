import { useState } from 'react';

import { Badge, Card, Chips, ErrorBox, H2, Loader, Muted, Row, Screen, statusTone } from '@/components/ui';
import { api } from '@/lib/api';
import { cropLabel } from '@/lib/store';
import { useApi } from '@/lib/useApi';

// Agreements, lease requests, AI predictions and the audit log.
export default function AdminMore() {
  const [tab, setTab] = useState<'agreements' | 'lease-requests' | 'farm-plans' | 'audit-logs'>('agreements');
  const { data, error, loading } = useApi(() => api<any[]>(`/api/admin/${tab}`), [tab]);
  return (
    <Screen>
      <Chips options={['agreements', 'lease-requests', 'farm-plans', 'audit-logs'] as const} value={tab} onChange={setTab}
        format={(v) => v.replace('-', ' ')} />
      <ErrorBox error={error} />
      {loading && !data ? <Loader /> : null}
      {data?.map((r: any) => (
        <Card key={r.id}>
          {tab === 'agreements' && (<>
            <Row style={{ justifyContent: 'space-between' }}><H2>#{r.id} {cropLabel(r.crop)}</H2><Badge text={r.status} tone={statusTone(r.status)} /></Row>
            <Muted>{r.land} · owner {r.owner} · farmer {r.farmer} · {r.farmer_share_pct}% farmer</Muted>
          </>)}
          {tab === 'lease-requests' && (<>
            <Row style={{ justifyContent: 'space-between' }}><H2>{r.land}</H2><Badge text={r.status} tone={statusTone(r.status)} /></Row>
            <Muted>{r.farmer} · {r.season} · {r.proposed_farmer_share}%</Muted>
          </>)}
          {tab === 'farm-plans' && <Muted>#{r.id} land {r.land_id ?? '-'} · {r.season} · {cropLabel(r.crop)} · profit ₹{Math.round(r.expected_profit_rs).toLocaleString('en-IN')}</Muted>}
          {tab === 'audit-logs' && <Muted>{new Date(r.created_at).toLocaleString()} · user {r.user_id ?? '-'} · {r.action} {r.entity ? `${r.entity}#${r.entity_id}` : ''}</Muted>}
        </Card>
      ))}
    </Screen>
  );
}
