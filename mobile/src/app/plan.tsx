import { router } from 'expo-router';

import { PlanView } from '@/components/PlanView';
import { Button, Empty, Muted, Screen } from '@/components/ui';
import { planStore } from '@/lib/store';

export default function PlanScreen() {
  const cur = planStore.get();
  if (!cur) {
    return (
      <Screen>
        <Empty icon="sparkles-outline" title="No plan yet" text="Run the AI planner first." />
        <Button title="Go back" onPress={() => router.back()} />
      </Screen>
    );
  }
  return (
    <Screen>
      <Muted>{cur.title}</Muted>
      <PlanView plan={cur.plan} />
    </Screen>
  );
}
