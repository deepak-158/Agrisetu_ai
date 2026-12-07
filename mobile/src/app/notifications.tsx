import { router } from 'expo-router';

import { Button, C, Card, Empty, ErrorBox, H2, Loader, Muted, Screen } from '@/components/ui';
import { api } from '@/lib/api';
import { Notification } from '@/lib/types';
import { useApi } from '@/lib/useApi';

const target = (n: Notification & { link?: string | null }) => {
  const m = n.link?.match(/^\/(agreements|requests)\/(\d+)/);
  if (!m) return null;
  return { pathname: m[1] === 'agreements' ? '/agreement/[id]' : '/request/[id]', params: { id: m[2] } } as const;
};

export default function Notifications() {
  const { data, error, loading, reload } = useApi(() => api<(Notification & { link?: string | null })[]>('/api/notifications'));
  const open = async (n: Notification & { link?: string | null }) => {
    if (!n.read) await api(`/api/notifications/${n.id}/read`, { method: 'POST' }).catch(() => {});
    const t = target(n);
    if (t) router.push(t as any); else reload();
  };
  return (
    <Screen>
      <Button title="Mark all read" variant="ghost" onPress={() => api('/api/notifications/read-all', { method: 'POST' }).then(reload)} />
      <ErrorBox error={error} />
      {loading && !data ? <Loader /> : null}
      {data?.map((n) => (
        <Card key={n.id} onPress={() => open(n)} style={!n.read ? { borderColor: C.green, backgroundColor: C.greenLight } : undefined}>
          <H2>{n.title}</H2>
          <Muted>{n.body}</Muted>
          <Muted style={{ fontSize: 11 }}>{new Date(n.created_at).toLocaleString()}</Muted>
        </Card>
      ))}
      {data?.length === 0 && <Empty icon="notifications-off-outline" title="No notifications" />}
    </Screen>
  );
}
