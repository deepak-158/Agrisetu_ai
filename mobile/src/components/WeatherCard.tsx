import { Ionicons } from '@expo/vector-icons';
import { useEffect, useState } from 'react';
import { ScrollView, View } from 'react-native';

import { api } from '@/lib/api';
import { useT } from '@/lib/i18n';

import { Badge, C, Card, H2, Muted, Note, Row, T } from './ui';

type Day = { date: string; temperature_2m_max: number; temperature_2m_min: number; precipitation_sum: number };
type Weather = { daily: Day[]; alerts: { date: string; type: string; severity: string; message: string }[];
  next_7_days_rain_mm: number; source: string; current?: { temperature_2m?: number; relative_humidity_2m?: number } };

export function WeatherCard({ landId, lat, lng }: { landId?: number; lat?: number | null; lng?: number | null }) {
  const t = useT();
  const [w, setW] = useState<Weather | null>(null);
  const [err, setErr] = useState<string | null>(null);
  useEffect(() => {
    const path = landId ? `/api/lands/${landId}/weather` : '/api/weather';
    const query = landId ? undefined : { lat: lat ?? undefined, lng: lng ?? undefined };
    if (!landId && (lat == null || lng == null)) return;
    api<Weather>(path, { query }).then(setW).catch((e) => setErr(e.message));
  }, [landId, lat, lng]);
  if (err) return <Card><H2>{t('Weather')}</H2><Muted>Weather unavailable: {err}</Muted></Card>;
  if (!w) return null;
  return (
    <Card>
      <Row style={{ justifyContent: 'space-between' }}>
        <H2>{t('Weather')} · next 10 days</H2>
        {w.current?.temperature_2m != null && <Badge text={`Now ${Math.round(w.current.temperature_2m)}°C`} tone="grey" />}
      </Row>
      <ScrollView horizontal showsHorizontalScrollIndicator={false}>
        <Row style={{ gap: 8 }}>
          {w.daily.map((d) => (
            <View key={d.date} style={{ alignItems: 'center', padding: 8, borderRadius: 10, backgroundColor: C.bg, minWidth: 62 }}>
              <Muted style={{ fontSize: 11 }}>{d.date.slice(5)}</Muted>
              <Ionicons name={d.precipitation_sum >= 2.5 ? 'rainy' : 'sunny'} size={20} color={d.precipitation_sum >= 2.5 ? C.blue : C.sun} />
              <T style={{ fontSize: 12 }}>{Math.round(d.temperature_2m_max)}°/{Math.round(d.temperature_2m_min)}°</T>
              <Muted style={{ fontSize: 11 }}>{Math.round(d.precipitation_sum || 0)} mm</Muted>
            </View>
          ))}
        </Row>
      </ScrollView>
      <Muted>Rain next 7 days: {w.next_7_days_rain_mm} mm · {w.source}</Muted>
      {w.alerts.map((a, i) => <Note key={i}>⚠️ {a.date}: {a.message}</Note>)}
    </Card>
  );
}
