import { AccountCard } from '@/components/AccountCard';
import { Bar, C, Card, ErrorBox, H1, H2, Loader, Row, Screen, Stat } from '@/components/ui';
import { api } from '@/lib/api';
import { cropLabel } from '@/lib/store';
import { useApi } from '@/lib/useApi';

export default function AdminHome() {
  const { data: s, error, loading } = useApi(() => api<any>('/api/admin/stats'));
  const dist = (obj: Record<string, number>, label = (k: string) => k) => {
    const max = Math.max(1, ...Object.values(obj || {}));
    return Object.entries(obj || {}).sort((a, b) => b[1] - a[1]).map(([k, v]) => <Bar key={k} label={label(k)} value={v} max={max} right={String(v)} />);
  };
  return (
    <Screen>
      <H1>Platform overview</H1>
      <ErrorBox error={error} />
      {loading && !s ? <Loader /> : null}
      {s && (<>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Users" value={String(s.total_users)} sub={`${s.farmers} farmers · ${s.landowners} owners`} />
          <Stat label="Lands" value={String(s.lands_total)} sub={`${s.lands_available} available · ${s.available_area_acres} acres`} />
        </Row>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Active agreements" value={String(s.active_agreements)} sub={`${s.area_under_active_agreements_acres} acres`} />
          <Stat label="Pending requests" value={String(s.lease_requests_pending)} />
        </Row>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="AI farm plans" value={String(s.farm_plans_generated)} sub={`${s.total_predicted_farming_area_acres} acres planned`} />
          <Stat label="Open complaints" value={String(s.open_complaints)} color={s.open_complaints ? C.red : undefined} />
        </Row>
        <Card><H2>Crops recommended by AI</H2>{dist(s.crop_distribution_ai_plans, cropLabel)}</Card>
        <Card><H2>Crops under agreements</H2>{dist(s.crop_distribution_agreements, cropLabel)}</Card>
        <Card><H2>Lands by state</H2>{dist(s.lands_by_state)}</Card>
      </>)}
      <AccountCard />
    </Screen>
  );
}
