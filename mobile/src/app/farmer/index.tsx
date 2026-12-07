import { router } from 'expo-router';
import { RefreshControl, ScrollView } from 'react-native';

import { LandCard } from '@/components/LandCard';
import { Button, C, Card, ErrorBox, H1, H2, Loader, Muted, Note, Row, Stat } from '@/components/ui';
import { WeatherCard } from '@/components/WeatherCard';
import { api, rs } from '@/lib/api';
import { cropLabel } from '@/lib/store';
import { useApi } from '@/lib/useApi';

export default function FarmerHome() {
  const dash = useApi(() => api('/api/dashboard'));
  const rec = useApi(() => api('/api/lands/recommended', { query: { limit: 3 } }));
  const prof = useApi(() => api('/api/profile/farmer'));
  const d: any = dash.data;
  return (
    <ScrollView style={{ backgroundColor: C.bg }} contentContainerStyle={{ padding: 16, gap: 12 }}
      refreshControl={<RefreshControl refreshing={dash.loading} onRefresh={() => { dash.reload(); rec.reload(); }} />}>
      <H1>Namaste{d ? `, ${d.name.split(' ')[0]}` : ''} 🌾</H1>
      <ErrorBox error={dash.error} />
      {d && (<>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Active agreements" value={String(d.active_agreements)} sub={`${d.farmed_area_acres} acres`} />
          <Stat label="Expected income" value={rs(d.expected_income_rs)} sub="from active agreements (AI estimate)" />
        </Row>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Pending requests" value={String(d.requests.PENDING)} />
          <Stat label="Upcoming season" value={d.upcoming_season} />
        </Row>
        {!d.profile_complete && (
          <Note>Complete your profile (location, preferred crops, budget) to get better AI land recommendations.</Note>
        )}
      </>)}
      <Row style={{ gap: 10 }}>
        <Button title="AI farm planner" icon="sparkles" onPress={() => router.push('/farmer/planner')} />
        <Button title="Find land" icon="search" variant="secondary" onPress={() => router.push('/farmer/lands')} />
      </Row>
      <H2>Recommended lands for you</H2>
      {rec.loading && !rec.data ? <Loader /> : null}
      <ErrorBox error={rec.error} />
      {(rec.data as any)?.results?.map((r: any) => (
        <LandCard key={r.land_id} land={r.land} score={r.suitability_score}
          extra={r.ai_crop ? `AI: ${cropLabel(r.ai_crop)} · expected profit ${rs(r.expected_profit_rs)}` : undefined} />
      ))}
      {(rec.data as any)?.results?.length === 0 && <Muted>No matching land yet — widen your distance or area in Profile.</Muted>}
      {prof.data && (prof.data as any).lat != null && <WeatherCard lat={(prof.data as any).lat} lng={(prof.data as any).lng} />}
      {d?.recent_plans?.length > 0 && (
        <Card>
          <H2>Recent AI plans</H2>
          {d.recent_plans.map((p: any) => <Muted key={p.id}>• {cropLabel(p.crop)} ({p.season}) — expected profit {rs(p.profit_rs)}</Muted>)}
        </Card>
      )}
    </ScrollView>
  );
}
