// Stand-alone AI planner: works for any plot, listed or not.
import { router } from 'expo-router';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { PickFromList } from '@/components/PickFromList';
import { Button, Card, Chips, ErrorBox, Field, H2, Muted, Row, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { cropLabel, IRRIGATIONS, planStore, SEASONS, SHARES, SOILS } from '@/lib/store';
import { FarmPlan } from '@/lib/types';

const num = (s: string) => (s.trim() === '' ? undefined : Number(s));

export default function Planner() {
  const [states, setStates] = useState<string[]>([]);
  const [districts, setDistricts] = useState<string[]>([]);
  const [crops, setCrops] = useState<Record<string, { seasons: string[] }>>({});
  const [state, setState] = useState('Madhya Pradesh');
  const [district, setDistrict] = useState('');
  const [season, setSeason] = useState<(typeof SEASONS)[number]>('rabi');
  const [soil, setSoil] = useState<(typeof SOILS)[number]>('black');
  const [irr, setIrr] = useState<(typeof IRRIGATIONS)[number]>('borewell');
  const [f, setF] = useState({ acres: '5', temp: '20', humidity: '', rain: '', ph: '', n: '', p: '', k: '', oc: '', price: '' });
  const [crop, setCrop] = useState<string | null>(null);
  const [share, setShare] = useState<number | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: keyof typeof f) => (v: string) => setF({ ...f, [k]: v });

  useEffect(() => {
    api<string[]>('/api/meta/states').then(setStates).catch(() => {});
    api('/api/meta/crops').then(setCrops).catch(() => {});
  }, []);
  useEffect(() => {
    if (state) api<string[]>('/api/meta/districts', { query: { state } }).then(setDistricts).catch(() => setDistricts([]));
  }, [state]);
  const chooseState = (s: string) => { setState(s); setDistrict(''); };

  const seasonCrops = Object.entries(crops).filter(([, v]) => v.seasons.includes(season)).map(([k]) => k);

  const run = async () => {
    setBusy(true);
    setError(null);
    try {
      const plan = await api<FarmPlan>('/api/farm-plan', { body: {
        state, district: district || undefined, season, land_size_acres: num(f.acres), soil_type: soil, irrigation: irr,
        temperature: num(f.temp), humidity: num(f.humidity), rainfall_mm: num(f.rain), ph: num(f.ph), nitrogen: num(f.n),
        phosphorus: num(f.p), potassium: num(f.k), organic_carbon: num(f.oc), crop: crop || undefined,
        market_price: crop ? num(f.price) : undefined, farmer_share: share || undefined,
      } });
      planStore.set(plan, `${f.acres} acres · ${district || state} · ${season}`);
      router.push('/plan');
    } catch (e: any) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  };

  return (
    <Screen>
      <Card>
        <H2>Where & when</H2>
        <PickFromList label="State" items={states} value={state} onChange={chooseState} />
        <PickFromList label="District (optional, improves accuracy)" items={districts} value={district} onChange={setDistrict} />
        <Chips label="Season" options={SEASONS} value={season} onChange={(v) => { setSeason(v); setCrop(null); }} />
        <Field label="Land size (acres)" value={f.acres} onChangeText={set('acres')} keyboardType="numeric" />
      </Card>
      <Card>
        <H2>Soil & water</H2>
        <Chips label="Soil type" options={SOILS} value={soil} onChange={setSoil} />
        <Chips label="Irrigation / water" options={IRRIGATIONS} value={irr} onChange={setIrr} />
        <Muted>Soil Health Card values (optional — more accurate fertiliser advice):</Muted>
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="pH" value={f.ph} onChangeText={set('ph')} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label="Org. carbon %" value={f.oc} onChangeText={set('oc')} keyboardType="decimal-pad" /></View>
        </Row>
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="N kg/ha" value={f.n} onChangeText={set('n')} keyboardType="numeric" /></View>
          <View style={{ flex: 1 }}><Field label="P kg/ha" value={f.p} onChangeText={set('p')} keyboardType="numeric" /></View>
          <View style={{ flex: 1 }}><Field label="K kg/ha" value={f.k} onChangeText={set('k')} keyboardType="numeric" /></View>
        </Row>
      </Card>
      <Card>
        <H2>Weather</H2>
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="Avg temp °C" value={f.temp} onChangeText={set('temp')} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label="Humidity %" value={f.humidity} onChangeText={set('humidity')} keyboardType="numeric" /></View>
        </Row>
        <Field label="Expected season rainfall (mm)" value={f.rain} onChangeText={set('rain')} keyboardType="numeric"
          hint="Leave empty to use the IMD normal for your state." />
      </Card>
      <Card>
        <H2>Optional</H2>
        <Chips label="Force a crop (else AI chooses)" options={seasonCrops} value={crop} onChange={(v) => setCrop(v === crop ? null : v)} format={cropLabel} />
        {crop && <Field label="Your market price ₹/quintal (optional)" value={f.price} onChangeText={set('price')} keyboardType="numeric" />}
        <Chips label="Farmer share % (else AI recommends)" options={SHARES} value={share as any} onChange={(v) => setShare(v === share ? null : v)} format={(v) => `${v}:${100 - Number(v)}`} />
      </Card>
      <ErrorBox error={error} />
      <Button title="Get AI farm plan" icon="sparkles" onPress={run} loading={busy} />
    </Screen>
  );
}
