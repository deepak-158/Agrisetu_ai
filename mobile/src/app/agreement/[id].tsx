import { useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { Badge, Button, C, Card, Chips, ErrorBox, Field, H1, H2, Loader, Muted, Note, Row, Screen, Stat, statusTone } from '@/components/ui';
import { api, rs } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { downloadAndShare } from '@/lib/download';
import { cropLabel } from '@/lib/store';
import { Agreement } from '@/lib/types';
import { useApi } from '@/lib/useApi';

const HEADS = ['seeds', 'fertilizer', 'pesticide', 'labour', 'irrigation', 'machinery', 'other'] as const;

export default function AgreementDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  const ag = useApi(() => api<any>(`/api/agreements/${id}`), [id]);
  const exps = useApi(() => api<any[]>(`/api/agreements/${id}/expenses`), [id]);
  const [err, setErr] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [head, setHead] = useState<(typeof HEADS)[number]>('seeds');
  const [amount, setAmount] = useState('');
  const [note, setNote] = useState('');
  const [qty, setQty] = useState('');
  const [price, setPrice] = useState('');
  const [preview, setPreview] = useState<any>(null);

  const act = async (fn: () => Promise<any>) => {
    setBusy(true); setErr(null);
    try { await fn(); ag.reload(); exps.reload(); } catch (e: any) { setErr(e.message); } finally { setBusy(false); }
  };

  if (!ag.data) return <Screen><ErrorBox error={ag.error} />{ag.loading && <Loader />}</Screen>;
  const a: Agreement = ag.data.agreement;
  const iAmOwner = user?.id === a.owner_id;
  const myAccepted = iAmOwner ? a.owner_accepted_at : a.farmer_accepted_at;
  const paidBy = iAmOwner ? 'OWNER' : 'FARMER';
  const settlement = a.settlement || preview?.[a.settlement_mode];

  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between' }}><H1>Agreement #{a.id}</H1><Badge text={a.status} tone={statusTone(a.status)} /></Row>
      <Muted>{ag.data.land.title} · {ag.data.land.area_acres} acres · {ag.data.land.district}, {ag.data.land.state}</Muted>
      <Row style={{ gap: 10, flexWrap: 'wrap' }}>
        <Stat label="Crop / season" value={cropLabel(a.crop)} sub={`${a.season}: ${a.start_date} → ${a.end_date}`} />
        <Stat label="Farmer : Owner" value={`${a.farmer_share_pct} : ${100 - a.farmer_share_pct}`} sub={a.settlement_mode.replace('_', ' ')} />
      </Row>
      <Card>
        <H2>Parties</H2>
        <Muted>Owner: {ag.data.owner.name} · {ag.data.owner.phone || '-'} · {ag.data.owner.email} {a.owner_accepted_at ? '✅' : '⏳'}</Muted>
        <Muted>Farmer: {ag.data.farmer.name} · {ag.data.farmer.phone || '-'} · {ag.data.farmer.email} {a.farmer_accepted_at ? '✅' : '⏳'}</Muted>
      </Card>
      <Card>
        <H2>Who pays what</H2>
        <Muted>Land: owner</Muted>
        {Object.entries(a.owner_pays).map(([h, f]) => (
          <Muted key={h}>{h}: {f >= 1 ? 'owner' : f <= 0 ? 'farmer' : `owner ${Math.round(f * 100)}% / farmer ${Math.round((1 - f) * 100)}%`}</Muted>
        ))}
      </Card>
      {a.status === 'PENDING_SIGNATURES' && !myAccepted && (
        <Button title="Accept agreement" icon="checkmark-done" loading={busy} onPress={() => act(() => api(`/api/agreements/${id}/accept`, { method: 'POST' }))} />
      )}
      {a.status === 'PENDING_SIGNATURES' && myAccepted && <Note>Waiting for the other party to accept.</Note>}
      <Button title="Download agreement PDF" variant="secondary" icon="download-outline"
        onPress={() => downloadAndShare(`/api/agreements/${id}/pdf`, `agrisetu_agreement_${id}.pdf`).catch((e) => setErr(e.message))} />

      {a.status === 'ACTIVE' && (
        <Card>
          <H2>Record an expense</H2>
          <Chips options={HEADS} value={head} onChange={setHead} />
          <Row style={{ gap: 8 }}>
            <View style={{ flex: 1 }}><Field label="Amount ₹" value={amount} onChangeText={setAmount} keyboardType="numeric" /></View>
            <View style={{ flex: 2 }}><Field label="Note" value={note} onChangeText={setNote} /></View>
          </Row>
          <Button title={`Add (paid by ${paidBy.toLowerCase()})`} loading={busy} onPress={() => act(async () => {
            await api(`/api/agreements/${id}/expenses`, { body: { head, amount_rs: Number(amount), paid_by: paidBy,
              spent_on: new Date().toISOString().slice(0, 10), note: note || undefined } });
            setAmount(''); setNote('');
          })} />
        </Card>
      )}
      {!!exps.data?.length && (
        <Card>
          <H2>Expenses ({rs(exps.data.reduce((s, e) => s + e.amount_rs, 0))})</H2>
          {exps.data.map((e) => <Muted key={e.id}>{e.spent_on} · {e.head} · {rs(e.amount_rs)} · paid by {e.paid_by.toLowerCase()}{e.note ? ` · ${e.note}` : ''}</Muted>)}
        </Card>
      )}
      {a.status === 'ACTIVE' && (
        <Card>
          <H2>Harvest & settlement</H2>
          <Row style={{ gap: 8 }}>
            <View style={{ flex: 1 }}><Field label="Harvest (quintal)" value={qty} onChangeText={setQty} keyboardType="decimal-pad" /></View>
            <View style={{ flex: 1 }}><Field label="Sale price ₹/q" value={price} onChangeText={setPrice} keyboardType="numeric" /></View>
          </Row>
          <Row style={{ gap: 8 }}>
            <Button title="Preview" variant="secondary" onPress={() => act(async () => setPreview(await api(`/api/agreements/${id}/settlement-preview`,
              { query: { harvest_quantity_q: qty, sale_price_per_q: price } })))} />
            <Button title="Finalise season" variant="danger" loading={busy} onPress={() => act(() => api(`/api/agreements/${id}/harvest`,
              { body: { harvest_quantity_q: Number(qty), sale_price_per_q: Number(price) } }))} />
          </Row>
        </Card>
      )}
      {settlement && (
        <Card style={{ borderColor: C.green }}>
          <H2>{a.settlement ? 'Final settlement' : 'Settlement preview'} ({settlement.mode.replace('_', ' ')})</H2>
          <Muted>Revenue {rs(settlement.revenue_rs)} · expenses {rs(settlement.total_expenses_rs)} (owner paid {rs(settlement.expenses_paid.owner_rs)}, farmer paid {rs(settlement.expenses_paid.farmer_rs)})</Muted>
          {settlement.balancing_transfer_owner_to_farmer_rs !== undefined && settlement.balancing_transfer_owner_to_farmer_rs !== 0 && (
            <Muted>Balancing: {settlement.balancing_transfer_owner_to_farmer_rs > 0 ? `owner owes farmer ${rs(settlement.balancing_transfer_owner_to_farmer_rs)}` : `farmer owes owner ${rs(-settlement.balancing_transfer_owner_to_farmer_rs)}`} for costs paid on the other party&apos;s behalf</Muted>
          )}
          <Row style={{ gap: 10, flexWrap: 'wrap' }}>
            <Stat label="Owner receives from sale" value={rs(settlement.final_payout_from_sale.owner_rs)} sub={`net profit ${rs(settlement.net_profit.owner_rs)}`} />
            <Stat label="Farmer receives from sale" value={rs(settlement.final_payout_from_sale.farmer_rs)} sub={`net profit ${rs(settlement.net_profit.farmer_rs)}`} />
          </Row>
        </Card>
      )}
      {['ACTIVE', 'PENDING_SIGNATURES'].includes(a.status) && (
        <Button title="Terminate agreement" variant="ghost" onPress={() => act(() => api(`/api/agreements/${id}/terminate`, { method: 'POST', query: { reason: 'Terminated from app' } }))} />
      )}
      <ErrorBox error={err} />
      <Muted style={{ fontSize: 11 }}>The generated agreement is a draft record of your terms, not automatically a registered legal contract. Check your state&apos;s land-leasing rules.</Muted>
    </Screen>
  );
}
