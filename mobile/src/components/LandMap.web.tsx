// Browser version: react-native-maps does not run on web, so show a Google Maps embed / link list instead.
import { Linking, Pressable, Text, View } from 'react-native';

import { C } from './ui';

type Pin = { id: number; lat: number; lng: number; title: string; approximate?: boolean };

export function LandMap({ pins, height = 220 }: {
  pins: Pin[]; height?: number; onPress?: (lat: number, lng: number) => void; onPinPress?: (id: number) => void;
}) {
  if (!pins.length) return null;
  const p = pins[0];
  const zoom = pins.length > 1 ? 7 : p.approximate ? 12 : 14;
  const src = `https://maps.google.com/maps?q=${p.lat},${p.lng}&z=${zoom}&output=embed`;
  return (
    <View style={{ gap: 6 }}>
      <View style={{ height, borderRadius: 12, overflow: 'hidden', borderWidth: 1, borderColor: C.border }}>
        <iframe title="map" src={src} style={{ border: 0, width: '100%', height: '100%' }} loading="lazy" />
      </View>
      {pins.length > 1 && pins.slice(0, 8).map((x) => (
        <Pressable key={x.id} onPress={() => Linking.openURL(`https://www.google.com/maps?q=${x.lat},${x.lng}`)}>
          <Text style={{ color: C.green, fontSize: 12 }}>📍 {x.title}{x.approximate ? ' (approx.)' : ''}</Text>
        </Pressable>
      ))}
    </View>
  );
}
