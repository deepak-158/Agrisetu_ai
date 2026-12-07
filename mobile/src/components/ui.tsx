import { Ionicons } from '@expo/vector-icons';
import { ReactNode } from 'react';
import {
  ActivityIndicator, Pressable, ScrollView, StyleProp, StyleSheet, Text, TextInput, TextInputProps, TextStyle,
  View, ViewStyle,
} from 'react-native';
import { useSafeAreaInsets } from 'react-native-safe-area-context';

export const C = {
  green: '#1F6F43', greenDark: '#16532F', greenLight: '#E7F3EC', leaf: '#4CAF50', soil: '#8A5A2B',
  sun: '#F2A900', bg: '#F6F7F4', card: '#FFFFFF', text: '#1B1F1C', muted: '#5F6B63', border: '#DDE3DE',
  red: '#C0392B', redLight: '#FDECEA', amber: '#B7791F', amberLight: '#FFF6E0', blue: '#2B6CB0',
};

export function Screen({ children, scroll = true, pad = true }: { children: ReactNode; scroll?: boolean; pad?: boolean }) {
  const insets = useSafeAreaInsets();
  const style = { padding: pad ? 16 : 0, paddingBottom: insets.bottom + 24, gap: 12 };
  if (!scroll) return <View style={[{ flex: 1, backgroundColor: C.bg }, style]}>{children}</View>;
  return (
    <ScrollView style={{ flex: 1, backgroundColor: C.bg }} contentContainerStyle={[style, { maxWidth: 900, width: '100%', alignSelf: 'center' }]}
      keyboardShouldPersistTaps="handled">
      {children}
    </ScrollView>
  );
}

export function Card({ children, style, onPress }: { children: ReactNode; style?: StyleProp<ViewStyle>; onPress?: () => void }) {
  const body = <View style={[s.card, style]}>{children}</View>;
  return onPress ? <Pressable onPress={onPress} style={({ pressed }) => pressed && { opacity: 0.8 }}>{body}</Pressable> : body;
}

export const H1 = ({ children }: { children: ReactNode }) => <Text style={s.h1}>{children}</Text>;
export const H2 = ({ children }: { children: ReactNode }) => <Text style={s.h2}>{children}</Text>;
export const T = ({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) => <Text style={[s.t, style]}>{children}</Text>;
export const Muted = ({ children, style }: { children: ReactNode; style?: StyleProp<TextStyle> }) => <Text style={[s.muted, style]}>{children}</Text>;
export const Row = ({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) => <View style={[s.row, style]}>{children}</View>;

export function Button({ title, onPress, variant = 'primary', loading, disabled, icon }: {
  title: string; onPress: () => void; variant?: 'primary' | 'secondary' | 'danger' | 'ghost'; loading?: boolean;
  disabled?: boolean; icon?: keyof typeof Ionicons.glyphMap;
}) {
  const bg = { primary: C.green, secondary: C.greenLight, danger: C.red, ghost: 'transparent' }[variant];
  const fg = variant === 'secondary' || variant === 'ghost' ? C.green : '#fff';
  return (
    <Pressable accessibilityRole="button" onPress={onPress} disabled={disabled || loading}
      style={({ pressed }) => [s.btn, { backgroundColor: bg, opacity: disabled ? 0.5 : pressed ? 0.85 : 1 },
        variant === 'ghost' && { borderWidth: 1, borderColor: C.border }]}>
      {loading ? <ActivityIndicator color={fg} /> : (
        <Row style={{ gap: 6, justifyContent: 'center' }}>
          {icon && <Ionicons name={icon} size={18} color={fg} />}
          <Text style={[s.btnText, { color: fg }]}>{title}</Text>
        </Row>
      )}
    </Pressable>
  );
}

export function Field({ label, hint, ...props }: TextInputProps & { label: string; hint?: string }) {
  return (
    <View style={{ gap: 4 }}>
      <Text style={s.label}>{label}</Text>
      <TextInput placeholderTextColor="#9AA59E" style={s.input} {...props} />
      {hint ? <Muted style={{ fontSize: 12 }}>{hint}</Muted> : null}
    </View>
  );
}

export function Chips<V extends string | number>({ label, options, value, onChange, format }: {
  label?: string; options: readonly V[]; value: V | null | undefined; onChange: (v: V) => void; format?: (v: V) => string;
}) {
  return (
    <View style={{ gap: 6 }}>
      {label ? <Text style={s.label}>{label}</Text> : null}
      <View style={s.wrap}>
        {options.map((o) => {
          const on = o === value;
          return (
            <Pressable key={String(o)} onPress={() => onChange(o)} style={[s.chip, on && s.chipOn]}>
              <Text style={[s.chipText, on && { color: '#fff' }]}>{format ? format(o) : String(o)}</Text>
            </Pressable>
          );
        })}
      </View>
    </View>
  );
}

export function Stat({ label, value, sub, color }: { label: string; value: string; sub?: string; color?: string }) {
  return (
    <View style={s.stat}>
      <Text style={s.statLabel}>{label}</Text>
      <Text style={[s.statValue, color ? { color } : null]}>{value}</Text>
      {sub ? <Text style={s.statSub}>{sub}</Text> : null}
    </View>
  );
}

export function Badge({ text, tone = 'green' }: { text: string; tone?: 'green' | 'amber' | 'red' | 'grey' }) {
  const map = { green: [C.greenLight, C.green], amber: [C.amberLight, C.amber], red: [C.redLight, C.red], grey: ['#EEF0EE', C.muted] };
  const [bg, fg] = map[tone];
  return <Text style={[s.badge, { backgroundColor: bg, color: fg }]}>{text}</Text>;
}

export function statusTone(st: string): 'green' | 'amber' | 'red' | 'grey' {
  if (['ACTIVE', 'ACCEPTED', 'AVAILABLE', 'COMPLETED', 'RESOLVED'].includes(st)) return 'green';
  if (['PENDING', 'PENDING_SIGNATURES', 'LEASED', 'OPEN'].includes(st)) return 'amber';
  if (['REJECTED', 'TERMINATED', 'INACTIVE'].includes(st)) return 'red';
  return 'grey';
}

export function ErrorBox({ error }: { error?: string | null }) {
  if (!error) return null;
  return <View style={s.error}><Ionicons name="alert-circle" size={18} color={C.red} /><Text style={{ color: C.red, flex: 1 }}>{error}</Text></View>;
}

export function Note({ children, tone = 'amber' }: { children: ReactNode; tone?: 'amber' | 'green' }) {
  return <View style={[s.note, tone === 'green' && { backgroundColor: C.greenLight, borderColor: '#BFE0CC' }]}><Text style={{ color: C.text, fontSize: 13, lineHeight: 18 }}>{children}</Text></View>;
}

export const Loader = () => <View style={{ padding: 40, alignItems: 'center' }}><ActivityIndicator size="large" color={C.green} /></View>;

export function Empty({ icon = 'leaf-outline', title, text }: { icon?: keyof typeof Ionicons.glyphMap; title: string; text?: string }) {
  return (
    <View style={{ alignItems: 'center', padding: 32, gap: 8 }}>
      <Ionicons name={icon} size={40} color={C.muted} />
      <Text style={s.h2}>{title}</Text>
      {text ? <Muted style={{ textAlign: 'center' }}>{text}</Muted> : null}
    </View>
  );
}

// horizontal bar used by the plan visuals
export function Bar({ label, value, max, color = C.green, right }: { label: string; value: number; max: number; color?: string; right?: string }) {
  const pct = max > 0 ? Math.max(2, Math.min(100, (Math.abs(value) / max) * 100)) : 0;
  return (
    <View style={{ gap: 3 }}>
      <Row style={{ justifyContent: 'space-between' }}><Text style={{ color: C.text, fontSize: 13 }}>{label}</Text><Text style={{ color: C.muted, fontSize: 13 }}>{right}</Text></Row>
      <View style={{ height: 10, backgroundColor: '#EDF1EE', borderRadius: 5, overflow: 'hidden' }}>
        <View style={{ width: `${pct}%`, height: '100%', backgroundColor: value < 0 ? C.red : color, borderRadius: 5 }} />
      </View>
    </View>
  );
}

const s = StyleSheet.create({
  card: { backgroundColor: C.card, borderRadius: 14, padding: 14, gap: 8, borderWidth: 1, borderColor: C.border },
  h1: { fontSize: 22, fontWeight: '700', color: C.text },
  h2: { fontSize: 16, fontWeight: '700', color: C.text },
  t: { fontSize: 14, color: C.text, lineHeight: 20 },
  muted: { fontSize: 13, color: C.muted, lineHeight: 18 },
  row: { flexDirection: 'row', alignItems: 'center' },
  btn: { borderRadius: 10, paddingVertical: 12, paddingHorizontal: 16, alignItems: 'center', justifyContent: 'center', minHeight: 46 },
  btnText: { fontSize: 15, fontWeight: '600' },
  label: { fontSize: 13, fontWeight: '600', color: C.text },
  input: { borderWidth: 1, borderColor: C.border, borderRadius: 10, paddingHorizontal: 12, paddingVertical: 10, fontSize: 15, backgroundColor: '#fff', color: C.text },
  wrap: { flexDirection: 'row', flexWrap: 'wrap', gap: 8 },
  chip: { paddingHorizontal: 12, paddingVertical: 7, borderRadius: 18, borderWidth: 1, borderColor: C.border, backgroundColor: '#fff' },
  chipOn: { backgroundColor: C.green, borderColor: C.green },
  chipText: { fontSize: 13, color: C.text, textTransform: 'capitalize' },
  stat: { flex: 1, minWidth: 140, backgroundColor: C.card, borderRadius: 12, padding: 12, borderWidth: 1, borderColor: C.border, gap: 2 },
  statLabel: { fontSize: 12, color: C.muted },
  statValue: { fontSize: 19, fontWeight: '700', color: C.text },
  statSub: { fontSize: 11, color: C.muted },
  badge: { alignSelf: 'flex-start', paddingHorizontal: 8, paddingVertical: 3, borderRadius: 8, fontSize: 11, fontWeight: '700', overflow: 'hidden' },
  error: { flexDirection: 'row', gap: 8, backgroundColor: C.redLight, padding: 10, borderRadius: 10, alignItems: 'center' },
  note: { backgroundColor: C.amberLight, borderWidth: 1, borderColor: '#F3DDA6', padding: 10, borderRadius: 10 },
});
