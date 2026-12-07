// Create or edit a land listing (owner). /land-form?id=12 edits.
import * as ImagePicker from 'expo-image-picker';
import * as Location from 'expo-location';
import { router, useLocalSearchParams, useNavigation } from 'expo-router';
import { useEffect, useState } from 'react';
import { Platform, View } from 'react-native';

import { LandMap } from '@/components/LandMap';
import { PickFromList } from '@/components/PickFromList';
import { Button, Card, Chips, ErrorBox, Field, H2, Muted, Note, Row, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { IRRIGATIONS, SHARES, SOILS } from '@/lib/store';
import { Land } from '@/lib/types';

const num = (s: string) => (s.trim() === '' ? null : Number(s));
const str = (v: any) => (v === null || v === undefined ? '' : String(v));

export default function LandForm() {
  const { id } = useLocalSearchParams<{ id?: string }>();
  const nav = useNavigation();
  const [states, setStates] = useState<string[]>([]);
  const [districts, setDistricts] = useState<string[]>([]);
  const [f, setF] = useState<Record<string, string>>({ title: '', description: '', state: '', district: '', village: '', lat: '', lng: '',
    area_acres: '', rent: '', ph: '', n: '', p: '', k: '', oc: '' });
  const [soil, setSoil] = useState<(typeof SOILS)[number]>('black');
  const [irr, setIrr] = useState<(typeof IRRIGATIONS)[number]>('none');
  const [share, setShare] = useState<number | null>(null);
  const [leaseType, setLeaseType] = useState<'share' | 'rent' | 'either'>('either');
  const [savedId, setSavedId] = useState<number | null>(id ? Number(id) : null);
  const [error, setError] = useState<string | null>(null);
  const [msg, setMsg] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (k: string) => (v: string) => setF((o) => ({ ...o, [k]: v }));

  useEffect(() => { nav.setOptions({ title: id ? 'Edit land' : 'List new land' }); }, [id, nav]);
  useEffect(() => { api<string[]>('/api/meta/states').then(setStates).catch(() => {}); }, []);
  useEffect(() => {
    if (f.state) api<string[]>('/api/meta/districts', { query: { state: f.state } }).then(setDistricts).catch(() => setDistricts([]));
  }, [f.state]);
  useEffect(() => {
    if (!id) return;
    api<Land>(`/api/lands/${id}`).then((l) => {
      setF({ title: l.title, description: str(l.description), state: l.state, district: str(l.district), village: str(l.village),
        lat: str(l.lat), lng: str(l.lng), area_acres: str(l.area_acres), rent: str(l.expected_rent_per_acre_year),
        ph: str(l.soil?.ph), n: str(l.soil?.nitrogen), p: str(l.soil?.phosphorus), k: str(l.soil?.potassium), oc: str(l.soil?.organic_carbon) });
      setSoil(l.soil_type); setIrr(l.irrigation); setShare(l.preferred_farmer_share ?? null); setLeaseType(l.lease_type as any);
    }).catch((e) => setError(e.message));
  }, [id]);

  const locate = async () => {
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return setError('Location permission denied');
    const pos = await Location.getCurrentPositionAsync({});
    setF((o) => ({ ...o, lat: pos.coords.latitude.toFixed(5), lng: pos.coords.longitude.toFixed(5) }));
  };

  const save = async () => {
    setBusy(true); setError(null); setMsg(null);
    const soilCard = { ph: num(f.ph), nitrogen: num(f.n), phosphorus: num(f.p), potassium: num(f.k), organic_carbon: num(f.oc),
      source: f.n || f.ph ? 'SOIL_HEALTH_CARD' : 'UNKNOWN' };
    const body: any = { title: f.title, description: f.description || null, area_acres: num(f.area_acres), soil_type: soil,
      irrigation: irr, expected_rent_per_acre_year: num(f.rent), preferred_farmer_share: share, lease_type: leaseType, soil: soilCard };
    try {
      if (savedId) {
        await api(`/api/lands/${savedId}`, { method: 'PATCH', body });
        setMsg('Saved.');
      } else {
        const l = await api<Land>('/api/lands', { body: { ...body, state: f.state, district: f.district || null,
          village: f.village || null, lat: num(f.lat), lng: num(f.lng) } });
        setSavedId(l.id);
        setMsg('Land listed! Add a photo below, or view the listing.');
      }
    } catch (e: any) { setError(e.message); } finally { setBusy(false); }
  };

  const addPhoto = async () => {
    const r = await ImagePicker.launchImageLibraryAsync({ mediaTypes: ['images'], quality: 0.7 });
    if (r.canceled || !r.assets?.length) return;
    const a = r.assets[0];
    const form = new FormData();
    if (Platform.OS === 'web') {
      const blob = await (await fetch(a.uri)).blob();
      form.append('file', blob, a.fileName || 'land.jpg');
    } else {
      form.append('file', { uri: a.uri, name: a.fileName || 'land.jpg', type: a.mimeType || 'image/jpeg' } as any);
    }
    try {
      await api(`/api/lands/${savedId}/images`, { form });
      setMsg('Photo uploaded.');
    } catch (e: any) { setError(e.message); }
  };

  const lat = num(f.lat), lng = num(f.lng);
  return (
    <Screen>
      <Card>
        <H2>Basic details</H2>
        <Field label="Title" value={f.title} onChangeText={set('title')} placeholder="e.g. 6 acre black soil farm with borewell" />
        <Field label="Description" value={f.description} onChangeText={set('description')} multiline />
        <Field label="Area (acres)" value={f.area_acres} onChangeText={set('area_acres')} keyboardType="decimal-pad" />
        <Chips label="Soil type" options={SOILS} value={soil} onChange={setSoil} />
        <Chips label="Irrigation" options={IRRIGATIONS} value={irr} onChange={setIrr} />
      </Card>
      {!savedId && (
        <Card>
          <H2>Location</H2>
          <PickFromList label="State" items={states} value={f.state} onChange={set('state')} />
          <PickFromList label="District" items={districts} value={f.district} onChange={set('district')} />
          <Field label="Village" value={f.village} onChangeText={set('village')} hint="Shown to a farmer only after you accept their request." />
          <Row style={{ gap: 8 }}>
            <View style={{ flex: 1 }}><Field label="Latitude" value={f.lat} onChangeText={set('lat')} keyboardType="decimal-pad" /></View>
            <View style={{ flex: 1 }}><Field label="Longitude" value={f.lng} onChangeText={set('lng')} keyboardType="decimal-pad" /></View>
          </Row>
          <Button title="Use my current location" variant="ghost" icon="locate" onPress={locate} />
          {lat != null && lng != null && (
            <LandMap pins={[{ id: 0, lat, lng, title: f.title || 'Land' }]}
              onPress={(la, ln) => setF((o) => ({ ...o, lat: la.toFixed(5), lng: ln.toFixed(5) }))} />
          )}
          <Muted>Tap the map to move the pin (mobile).</Muted>
        </Card>
      )}
      <Card>
        <H2>Soil Health Card (optional)</H2>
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
        <H2>Terms you prefer</H2>
        <Chips label="Arrangement" options={['share', 'rent', 'either'] as const} value={leaseType} onChange={setLeaseType}
          format={(v) => ({ share: 'Crop share', rent: 'Fixed rent', either: 'Either' })[v]} />
        <Field label="Expected rent ₹/acre/year" value={f.rent} onChangeText={set('rent')} keyboardType="numeric"
          hint="Also used as the value of your land in the fair-share calculation." />
        <Chips label="Preferred farmer share" options={SHARES} value={share as any} onChange={setShare} format={(v) => `${v}:${100 - Number(v)}`} />
      </Card>
      <ErrorBox error={error} />
      {msg && <Note tone="green">{msg}</Note>}
      <Button title={savedId ? 'Save changes' : 'List land'} onPress={save} loading={busy} />
      {savedId && (<>
        <Button title="Add photo" variant="secondary" icon="image-outline" onPress={addPhoto} />
        <Button title="View listing" variant="ghost" onPress={() => router.replace({ pathname: '/land/[id]', params: { id: String(savedId) } })} />
      </>)}
    </Screen>
  );
}
