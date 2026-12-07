import { Ionicons } from '@expo/vector-icons';
import { router } from 'expo-router';
import { Image, View } from 'react-native';

import { API_URL, rs } from '@/lib/api';
import { Land } from '@/lib/types';

import { Badge, C, Card, H2, Muted, Row, statusTone } from './ui';

export function LandCard({ land, score, extra }: { land: Land; score?: number; extra?: string }) {
  return (
    <Card onPress={() => router.push({ pathname: '/land/[id]', params: { id: String(land.id) } })}>
      <Row style={{ gap: 12, alignItems: 'flex-start' }}>
        {land.images[0] ? (
          <Image source={{ uri: `${API_URL}${land.images[0]}` }} style={{ width: 72, height: 72, borderRadius: 10 }} />
        ) : (
          <View style={{ width: 72, height: 72, borderRadius: 10, backgroundColor: C.greenLight, alignItems: 'center', justifyContent: 'center' }}>
            <Ionicons name="leaf" size={30} color={C.green} />
          </View>
        )}
        <View style={{ flex: 1, gap: 3 }}>
          <Row style={{ justifyContent: 'space-between', gap: 8 }}>
            <View style={{ flex: 1 }}><H2>{land.title}</H2></View>
            {score !== undefined ? <Badge text={`${Math.round(score)}% match`} tone={score >= 70 ? 'green' : score >= 45 ? 'amber' : 'grey'} />
              : <Badge text={land.status} tone={statusTone(land.status)} />}
          </Row>
          <Muted>{[land.district, land.state].filter(Boolean).join(', ')}{land.distance_km != null ? ` · ${land.distance_km} km` : ''}</Muted>
          <Muted>{land.area_acres} acres · {land.soil_type} soil · irrigation: {land.irrigation}</Muted>
          <Muted>
            {land.expected_rent_per_acre_year ? `${rs(land.expected_rent_per_acre_year)}/acre/yr` : 'Rent negotiable'}
            {land.preferred_farmer_share ? ` · prefers ${land.preferred_farmer_share}% farmer share` : ''}
          </Muted>
          {extra ? <Muted style={{ color: C.green }}>{extra}</Muted> : null}
        </View>
      </Row>
    </Card>
  );
}
