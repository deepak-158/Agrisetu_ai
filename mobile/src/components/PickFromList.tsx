import { useMemo, useState } from 'react';
import { Pressable, Text, View } from 'react-native';

import { C, Field } from './ui';

// Text field with type-ahead suggestions (states, districts).
export function PickFromList({ label, items, value, onChange, placeholder }: {
  label: string; items: string[]; value: string; onChange: (v: string) => void; placeholder?: string;
}) {
  const [q, setQ] = useState<string | null>(null);        // text being typed; null = show the chosen value
  const matches = useMemo(() => (q ? items.filter((i) => i.toLowerCase().includes(q.toLowerCase())).slice(0, 6) : []), [q, items]);
  return (
    <View style={{ gap: 4 }}>
      <Field label={label} value={q ?? value} onChangeText={(t) => { setQ(t); if (!t) onChange(''); }} placeholder={placeholder} />
      {matches.map((m) => (
        <Pressable key={m} onPress={() => { onChange(m); setQ(null); }} style={{ paddingVertical: 6, paddingHorizontal: 10, backgroundColor: C.greenLight, borderRadius: 8 }}>
          <Text style={{ color: C.green }}>{m}</Text>
        </Pressable>
      ))}
    </View>
  );
}
