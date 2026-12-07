import { router } from 'expo-router';

import { LandCard } from '@/components/LandCard';
import { Button, Empty, ErrorBox, Loader, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { Land } from '@/lib/types';
import { useApi } from '@/lib/useApi';

export default function MyLands() {
  const { data, error, loading } = useApi(() => api<Land[]>('/api/lands/mine'));
  return (
    <Screen>
      <Button title="List a new land" icon="add-circle-outline" onPress={() => router.push('/land-form')} />
      <ErrorBox error={error} />
      {loading && !data ? <Loader /> : null}
      {data?.map((l) => <LandCard key={l.id} land={l} />)}
      {data?.length === 0 && <Empty icon="map-outline" title="No lands yet" text="Add your land with soil and irrigation details." />}
    </Screen>
  );
}
