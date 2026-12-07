import { router, useLocalSearchParams } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { LandMap } from '@/components/LandMap';
import { Badge, Button, C, Card, Chips, ErrorBox, Field, H1, H2, Loader, Muted, Note, Row, Screen, Stat, statusTone } from '@/components/ui';
import { WeatherCard } from '@/components/WeatherCard';
import { api, rs } from '@/lib/api';
import { useAuth } from '@/lib/auth';
import { useT } from '@/lib/i18n';
import { cropLabel, planStore, SEASONS, SHARES } from '@/lib/store';
import { FarmPlan, Land } from '@/lib/types';
import { useApi } from '@/lib/useApi';

export default function LandDetail() {
  const { id } = useLocalSearchParams<{ id: string }>();
  const { user } = useAuth();
  const t = useT();
  const land = useApi(() => api<Land>(`/api/lands/${id}`), [id]);
  const isFarmer = user?.role === 'FARMER';
  const isOwner = land.data && user?.id === land.data.owner_id;
  const [season, setSeason] = useState<(typeof SEASONS)[number]>('rabi');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const suit = useApi(() => (isFarmer ? api<any>(`/api/lands/${id}/suitability`, { query: { season } }) : Promise.resolve(null)),
    [id, season, isFarmer]);

  // lease request form
  const [share, setShare] = useState<number>(75);
  const [mode, setMode] = useState<'produce_share' | 'profit_share'>('produce_share');
  const [crop, setCrop] = useState('');
  const [message, setMessage] = useState('');
  const [sent, setSent] = useState<string | null>(null);

  const runPlan = async () => {
    setBusy(true); setError(null);
    try {
      const r = await api<{ plan: FarmPlan }>(`/api/lands/${id}/farm-plan`, { body: { season, farmer_share: isFarmer ? share : undefined } });
      planStore.set(r.plan, `${land.data?.title} · ${season}`, Number(id));
      router.push('/plan');
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  const request = async () => {
    setBusy(true); setError(null);
    try {
      const r = await api<any>('/api/lease-requests', { body: { land_id: Number(id), season, proposed_farmer_share: share,
        settlement_mode: mode, proposed_crop: crop || undefined, message: message || undefined } });
      setSent(`Request #${r.id} sent to the owner.`);
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  const deactivate = async () => {
    try {
      await api(`/api/lands/${id}`, { method: 'PATCH', body: { status: land.data?.status === 'AVAILABLE' ? 'INACTIVE' : 'AVAILABLE' } });
      land.reload();
    } catch (e: any) { setError(e.message); }
  };

  if (!land.data) return <Screen><ErrorBox error={land.error} />{land.loading && <Loader />}</Screen>;
  const l = land.data;
  return (
    <Screen>
      <Row style={{ justifyContent: 'space-between', gap: 8 }}>
        <View style={{ flex: 1 }}><H1>{l.title}</H1></View>
        <Badge text={l.status} tone={statusTone(l.status)} />
      </Row>
      <Muted>{[l.village, l.district, l.state].filter(Boolean).join(', ')} · listed by {l.owner_name}</Muted>
      <Row style={{ gap: 10, flexWrap: 'wrap' }}>
        <Stat label="Area" value={`${l.area_acres} acres`} />
        <Stat label="Soil / water" value={l.soil_type} sub={`irrigation: ${l.irrigation}`} />
        <Stat label="Rent" value={l.expected_rent_per_acre_year ? rs(l.expected_rent_per_acre_year) : '-'} sub="per acre per year" />
      </Row>
      {l.description ? <Card><T2>{l.description}</T2></Card> : null}
      {l.lat != null && l.lng != null && (
        <Card>
          <LandMap pins={[{ id: l.id, lat: l.lat, lng: l.lng, title: l.title, approximate: l.location_is_approximate }]} />
          {l.location_is_approximate && <Muted>Approximate area (±2 km). The exact spot is shared after the owner accepts.</Muted>}
        </Card>
      )}
      <Card>
        <H2>Soil Health Card</H2>
        {l.soil ? (
          <Muted>pH {l.soil.ph ?? '-'} · N {l.soil.nitrogen ?? '-'} · P {l.soil.phosphorus ?? '-'} · K {l.soil.potassium ?? '-'} kg/ha · OC {l.soil.organic_carbon ?? '-'}% ({l.soil.source?.replace(/_/g, ' ').toLowerCase()})</Muted>
        ) : <Muted>No soil test uploaded — AI will assume average fertility.</Muted>}
      </Card>

      <Card>
        <H2>AI for this land</H2>
        <Chips label={t('Season')} options={SEASONS} value={season} onChange={setSeason} />
        {isFarmer && suit.data && (
          <View style={{ gap: 6 }}>
            <Row style={{ justifyContent: 'space-between' }}>
              <T2>Match with your profile</T2>
              <Badge text={`${Math.round(suit.data.suitability_score)}/100`} tone={suit.data.suitability_score >= 70 ? 'green' : 'amber'} />
            </Row>
            {suit.data.breakdown.map((b: any) => <Muted key={b.factor}>• {b.factor.replace('_', ' ')} ({b.score}%): {b.explanation}</Muted>)}
            {suit.data.ai_crop && <Muted style={{ color: C.green }}>AI best crop: {cropLabel(suit.data.ai_crop)} · expected profit {rs(suit.data.expected_profit_rs)}</Muted>}
          </View>
        )}
        <Button title={t('Get AI farm plan')} icon="sparkles" onPress={runPlan} loading={busy} />
      </Card>

      {l.lat != null && <WeatherCard landId={l.id} />}

      {isFarmer && l.status === 'AVAILABLE' && (
        <Card>
          <H2>{t('Request lease')}</H2>
          <Chips label="Your share (farmer : owner)" options={SHARES} value={share as any} onChange={setShare} format={(v) => `${v}:${100 - Number(v)}`} />
          <Chips label="Settlement" options={['produce_share', 'profit_share'] as const} value={mode} onChange={setMode}
            format={(v) => (v === 'produce_share' ? 'Produce share' : 'Profit share')} />
          <Field label="Crop (optional, e.g. gram)" value={crop} onChangeText={setCrop} autoCapitalize="none" />
          <Field label="Message to owner" value={message} onChangeText={setMessage} multiline />
          {sent ? <Note tone="green">{sent}</Note> : <Button title="Send request" icon="send" onPress={request} loading={busy} />}
        </Card>
      )}
      {isOwner && (
        <Card>
          <H2>Manage</H2>
          <Button title="Edit listing / add photo" variant="secondary" onPress={() => router.push({ pathname: '/land-form', params: { id: String(l.id) } })} />
          {l.status !== 'LEASED' && <Button title={l.status === 'AVAILABLE' ? 'Hide listing' : 'Make available'} variant="ghost" onPress={deactivate} />}
        </Card>
      )}
      <ErrorBox error={error || suit.error} />
    </Screen>
  );
}

const T2 = ({ children }: { children: React.ReactNode }) => <Muted style={{ color: C.text, fontSize: 14 }}>{children}</Muted>;
