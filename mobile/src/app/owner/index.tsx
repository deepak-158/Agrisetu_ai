import { router } from 'expo-router';

import { Button, ErrorBox, H1, Loader, Note, Row, Screen, Stat } from '@/components/ui';
import { api, rs } from '@/lib/api';
import { useApi } from '@/lib/useApi';

export default function OwnerHome() {
  const { data, error, loading } = useApi(() => api<any>('/api/dashboard'));
  return (
    <Screen>
      <H1>Namaste{data ? `, ${data.name.split(' ')[0]}` : ''} 🏡</H1>
      <ErrorBox error={error} />
      {loading && !data ? <Loader /> : null}
      {data && (<>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="My lands" value={String(data.lands)} sub={`${data.total_area_acres} acres`} />
          <Stat label="Available / leased" value={`${data.lands_available} / ${data.lands_leased}`} />
        </Row>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Pending requests" value={String(data.pending_requests)} color={data.pending_requests ? '#B7791F' : undefined} />
          <Stat label="Active agreements" value={String(data.active_agreements)} />
        </Row>
        <Row style={{ gap: 10, flexWrap: 'wrap' }}>
          <Stat label="Expected income (active)" value={rs(data.expected_income_rs)} sub="AI estimate, produce-share" />
          <Stat label="Settled earnings" value={rs(data.settled_earnings_rs)} />
        </Row>
        {data.lands === 0 && <Note>List your first land - farmers nearby will see it with an AI crop & profit estimate.</Note>}
      </>)}
      <Button title="List a new land" icon="add-circle-outline" onPress={() => router.push('/land-form')} />
      {data?.pending_requests > 0 && <Button title="Review requests" variant="secondary" onPress={() => router.push('/owner/requests')} />}
    </Screen>
  );
}
