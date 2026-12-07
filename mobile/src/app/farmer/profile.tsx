import * as Location from 'expo-location';
import { useEffect, useState } from 'react';
import { View } from 'react-native';

import { AccountCard } from '@/components/AccountCard';
import { Button, Card, Chips, ErrorBox, Field, H2, Loader, Muted, Note, Row, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { CROP_LABEL, SHARES, SOILS } from '@/lib/store';

const num = (s: string) => (s.trim() === '' ? null : Number(s));
const str = (v: any) => (v === null || v === undefined ? '' : String(v));

export default function FarmerProfile() {
  const [p, setP] = useState<any>(null);
  const [f, setF] = useState<Record<string, string>>({});
  const [crops, setCrops] = useState<string[]>([]);
  const [soils, setSoils] = useState<string[]>([]);
  const [share, setShare] = useState<number | null>(null);
  const [irrReq, setIrrReq] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api('/api/profile/farmer').then((d: any) => {
      setP(d);
      setF({ experience_years: str(d.experience_years), desired_area_min: str(d.desired_area_min), desired_area_max: str(d.desired_area_max),
        preferred_state: str(d.preferred_state), preferred_district: str(d.preferred_district), lat: str(d.lat), lng: str(d.lng),
        max_distance_km: str(d.max_distance_km), budget_max_rent_per_acre: str(d.budget_max_rent_per_acre),
        investment_capacity_rs: str(d.investment_capacity_rs), bio: str(d.bio) });
      setCrops(d.preferred_crops || []); setSoils(d.soil_preference || []); setShare(d.preferred_farmer_share); setIrrReq(d.irrigation_required);
    }).catch((e) => setError(e.message));
  }, []);
  const set = (k: string) => (v: string) => setF({ ...f, [k]: v });
  const toggle = (arr: string[], v: string, setter: (a: string[]) => void) => setter(arr.includes(v) ? arr.filter((x) => x !== v) : [...arr, v]);

  const locate = async () => {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return setError('Location permission denied');
    const pos = await Location.getCurrentPositionAsync({});
    setF({ ...f, lat: pos.coords.latitude.toFixed(4), lng: pos.coords.longitude.toFixed(4) });
  };

  const save = async () => {
    setBusy(true); setError(null); setMsg(null);
    try {
      await api('/api/profile/farmer', { method: 'PUT', body: {
        experience_years: num(f.experience_years) ?? 0, preferred_crops: crops, soil_preference: soils,
        desired_area_min: num(f.desired_area_min), desired_area_max: num(f.desired_area_max),
        preferred_state: f.preferred_state || null, preferred_district: f.preferred_district || null,
        lat: num(f.lat), lng: num(f.lng), max_distance_km: num(f.max_distance_km) ?? 50, irrigation_required: irrReq,
        budget_max_rent_per_acre: num(f.budget_max_rent_per_acre), investment_capacity_rs: num(f.investment_capacity_rs),
        preferred_farmer_share: share, bio: f.bio || null } });
      setMsg('Profile saved - recommendations updated.');
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  if (!p) return <Screen><ErrorBox error={error} />{!error && <Loader />}</Screen>;
  return (
    <Screen>
      <AccountCard />
      <Card>
        <H2>Farming profile</H2>
        <Muted>Used by the AI to recommend land that fits you.</Muted>
        <Field label="Experience (years)" value={f.experience_years} onChangeText={set('experience_years')} keyboardType="numeric" />
        <Chips label="Crops you grow (tap to select several)" options={Object.keys(CROP_LABEL)} value={null}
          onChange={(v) => toggle(crops, v, setCrops)} format={(v) => (crops.includes(v) ? `✓ ${CROP_LABEL[v]}` : CROP_LABEL[v])} />
        <Chips label="Preferred soil" options={SOILS} value={null} onChange={(v) => toggle(soils, v, setSoils)} format={(v) => (soils.includes(v) ? `✓ ${v}` : v)} />
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="Min acres" value={f.desired_area_min} onChangeText={set('desired_area_min')} keyboardType="numeric" /></View>
          <View style={{ flex: 1 }}><Field label="Max acres" value={f.desired_area_max} onChangeText={set('desired_area_max')} keyboardType="numeric" /></View>
        </Row>
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="Preferred state" value={f.preferred_state} onChangeText={set('preferred_state')} /></View>
          <View style={{ flex: 1 }}><Field label="District" value={f.preferred_district} onChangeText={set('preferred_district')} /></View>
        </Row>
        <Row style={{ gap: 8, alignItems: 'flex-end' }}>
          <View style={{ flex: 1 }}><Field label="Latitude" value={f.lat} onChangeText={set('lat')} keyboardType="decimal-pad" /></View>
          <View style={{ flex: 1 }}><Field label="Longitude" value={f.lng} onChangeText={set('lng')} keyboardType="decimal-pad" /></View>
        </Row>
        <Button title="Use my current location" variant="ghost" icon="locate" onPress={locate} />
        <Field label="Max distance (km)" value={f.max_distance_km} onChangeText={set('max_distance_km')} keyboardType="numeric" />
        <Chips label="Need irrigated land?" options={['yes', 'no'] as const} value={irrReq ? 'yes' : 'no'} onChange={(v) => setIrrReq(v === 'yes')} />
        <Field label="Max rent ₹/acre/year" value={f.budget_max_rent_per_acre} onChangeText={set('budget_max_rent_per_acre')} keyboardType="numeric" />
        <Field label="Money you can invest (₹)" value={f.investment_capacity_rs} onChangeText={set('investment_capacity_rs')} keyboardType="numeric" />
        <Chips label="Preferred farmer share" options={SHARES} value={share as any} onChange={setShare} format={(v) => `${v}%`} />
        <Field label="About you" value={f.bio} onChangeText={set('bio')} multiline />
        <ErrorBox error={error} />
        {msg && <Note tone="green">{msg}</Note>}
        <Button title="Save profile" onPress={save} loading={busy} />
      </Card>
    </Screen>
  );
}
