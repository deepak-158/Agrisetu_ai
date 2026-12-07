import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';

import { PlanView } from '@/components/PlanView';
import { Badge, Button, Card, ErrorBox, Field, H1, H2, Loader, Muted, Note, Row, Screen, statusTone } from '@/components/ui';
import { api } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { cropLabel } from '@/lib/store';
import { FarmPlan, LeaseRequest } from '@/lib/types';
import { useApi } from '@/lib/useApi';

export default function RequestDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  const { data, error, loading, reload } = useApi(() => api<{ request: LeaseRequest; farm_plan: FarmPlan | null }>(`/api/lease-requests/${id}`), [id]);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState<string | null>(null);

  const respond = async (accept: boolean) => {
    setBusy(true); setErr(null);
    try {
      const r = await api<any>(`/api/lease-requests/${id}/respond`, { body: { accept, note: note || undefined } });
      if (r.agreement_id) router.replace({ pathname: '/agreement/[id]', params: { id: String(r.agreement_id) } });
      else reload();
    } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };
  const withdraw = async () => {
    try { await api(`/api/lease-requests/${id}/withdraw`, { method: 'POST' }); reload(); } catch (e: any) { setErr(e.message); }
  };

  if (!data) return <Screen><ErrorBox error={error} />{loading && <Loader />}</Screen>;
  const r = data.request;
  const isOwner = user?.role === 'LANDOWNER';
  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between' }}><H1>{r.land_title}</H1><Badge text={r.status} tone={statusTone(r.status)} /></Row>
      <Card>
        <Muted>Farmer: {r.farmer_name} · season {r.season} · crop {r.proposed_crop ? cropLabel(r.proposed_crop) : 'AI choice'}</Muted>
        <Muted>Proposed split: farmer {r.proposed_farmer_share}% : owner {100 - r.proposed_farmer_share}% · {r.settlement_mode.replace('_', ' ')}</Muted>
        {r.message ? <Note>“{r.message}”</Note> : null}
        {r.response_note ? <Muted>Owner&apos;s note: {r.response_note}</Muted> : null}
      </Card>
      {isOwner && <FarmerInfo userId={r.farmer_id} />}
      {isOwner && r.status === 'PENDING' && (
        <Card>
          <H2>Your decision</H2>
          <Field label="Note to farmer (optional)" value={note} onChangeText={setNote} multiline />
          <Row style={{ gap: 10 }}>
            <Button title="Accept" icon="checkmark" onPress={() => respond(true)} loading={busy} />
            <Button title="Decline" variant="danger" onPress={() => respond(false)} loading={busy} />
          </Row>
          <Muted>Accepting creates a draft agreement that both of you must accept. Your contact details become visible to this farmer.</Muted>
        </Card>
      )}
      {!isOwner && r.status === 'PENDING' && <Button title="Withdraw request" variant="ghost" onPress={withdraw} />}
      <ErrorBox error={err} />
      {data.farm_plan && (<><H2>AI farm plan for this proposal</H2><PlanView plan={data.farm_plan} /></>)}
    </Screen>
  );
}

function FarmerInfo({ userId }: { userId: number }) {
  const { data } = useApi(() => api<any>(`/api/profile/users/${userId}`), [userId]);
  if (!data) return null;
  return (
    <Card>
      <H2>About the farmer</H2>
      <Muted>{data.name} · {data.experience_years ?? 0} years experience</Muted>
      {data.preferred_crops?.length ? <Muted>Grows: {data.preferred_crops.map(cropLabel).join(', ')}</Muted> : null}
      {data.bio ? <Muted>{data.bio}</Muted> : null}
      <Muted>{data.contact_visible ? `Contact: ${data.phone || '-'} · ${data.email}` : 'Contact details are shared after you accept.'}</Muted>
    </Card>
  );
}
