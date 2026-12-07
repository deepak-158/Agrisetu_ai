import * as Location from 'expo-location';
import { router } from 'expo-router';
import { useState } from 'react';
import { View } from 'react-native';

import { LandCard } from '@/components/LandCard';
import { LandMap } from '@/components/LandMap';
import { Button, Card, Chips, Empty, ErrorBox, Field, Loader, Muted, Row, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { IRRIGATIONS, SOILS } from '@/lib/store';
import { Land } from '@/lib/types';
import { useApi } from '@/lib/useApi';

export default function FindLand() {
  const [state, setState] = useState('');
  const [district, setDistrict] = useState('');
  const [soil, setSoil] = useState<string | null>(null);
  const [irr, setIrr] = useState<string | null>(null);
  const [minArea, setMinArea] = useState('');
  const [maxRent, setMaxRent] = useState('');
  const [near, setNear] = useState<{ lat: number; lng: number } | null>(null);
  const [radius, setRadius] = useState<number>(50);
  const [view, setView] = useState<'list' | 'map'>('list');
  const [locError, setLocError] = useState<string | null>(null);
  const [query, setQuery] = useState<any>({});

  const res = useApi(() => api<{ total: number; items: Land[] }>('/api/lands', { query }), [JSON.stringify(query)]);

  const apply = () => setQuery({
    state: state || undefined, district: district || undefined, soil_type: soil || undefined, irrigation: irr || undefined,
    min_area: minArea || undefined, max_rent: maxRent || undefined, near_lat: near?.lat, near_lng: near?.lng,
    radius_km: near ? radius : undefined, sort: near ? 'distance' : 'newest', page_size: 50,
  });

  const useMyLocation = async () => {
    setLocError(null);
    const { status } = await Location.requestForegroundPermissionsAsync();
    if (status !== 'granted') return setLocError('Location permission denied');
    const pos = await Location.getCurrentPositionAsync({});
    setNear({ lat: pos.coords.latitude, lng: pos.coords.longitude });
  };

  const items = res.data?.items || [];
  return (
    <Screen>
      <Card>
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="State" value={state} onChangeText={setState} placeholder="e.g. Madhya Pradesh" /></View>
          <View style={{ flex: 1 }}><Field label="District" value={district} onChangeText={setDistrict} placeholder="optional" /></View>
        </Row>
        <Chips label="Soil" options={SOILS} value={soil} onChange={(v) => setSoil(v === soil ? null : v)} />
        <Chips label="Irrigation" options={IRRIGATIONS} value={irr} onChange={(v) => setIrr(v === irr ? null : v)} />
        <Row style={{ gap: 8 }}>
          <View style={{ flex: 1 }}><Field label="Min area (acres)" value={minArea} onChangeText={setMinArea} keyboardType="numeric" /></View>
          <View style={{ flex: 1 }}><Field label="Max rent ₹/acre/yr" value={maxRent} onChangeText={setMaxRent} keyboardType="numeric" /></View>
        </Row>
        <Row style={{ gap: 8, flexWrap: 'wrap' }}>
          <Button title={near ? `Near me ✓` : 'Near me'} variant="ghost" icon="locate" onPress={near ? () => setNear(null) : useMyLocation} />
          {near && <Chips options={[25, 50, 100, 200] as const} value={radius as any} onChange={setRadius} format={(v) => `${v} km`} />}
        </Row>
        <ErrorBox error={locError} />
        <Button title="Search" icon="search" onPress={apply} />
      </Card>
      <Row style={{ justifyContent: 'space-between' }}>
        <Muted>{res.data ? `${res.data.total} lands found` : ''}</Muted>
        <Chips options={['list', 'map'] as const} value={view} onChange={setView} />
      </Row>
      <ErrorBox error={res.error} />
      {res.loading && !res.data ? <Loader /> : null}
      {view === 'map' && items.some((l) => l.lat != null) && (
        <LandMap height={360} pins={items.filter((l) => l.lat != null).map((l) => ({ id: l.id, lat: l.lat!, lng: l.lng!, title: l.title, approximate: l.location_is_approximate }))}
          onPinPress={(id) => router.push({ pathname: '/land/[id]', params: { id: String(id) } })} />
      )}
      {items.map((l) => <LandCard key={l.id} land={l} />)}
      {res.data && !items.length && <Empty icon="map-outline" title="No land matches" text="Try removing some filters." />}
      <Muted style={{ fontSize: 11 }}>Exact locations are shown only after the owner accepts your request.</Muted>
    </Screen>
  );
}
