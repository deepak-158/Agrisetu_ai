// Native map (Google Maps on Android, Apple/Google Maps on iOS) - see LandMap.web.tsx for the browser version.
import MapView, { Marker, Circle } from 'react-native-maps';

type Pin = { id: number; lat: number; lng: number; title: string; approximate?: boolean };

export function LandMap({ pins, height = 220, onPress, onPinPress }: {
  pins: Pin[]; height?: number; onPress?: (lat: number, lng: number) => void; onPinPress?: (id: number) => void;
}) {
  const first = pins[0] || { lat: 23.2, lng: 77.4 };
  return (
    <MapView
      style={{ height, width: '100%', borderRadius: 12 }}
      initialRegion={{ latitude: first.lat, longitude: first.lng, latitudeDelta: pins.length > 1 ? 3 : 0.2, longitudeDelta: pins.length > 1 ? 3 : 0.2 }}
      onPress={(e) => onPress?.(e.nativeEvent.coordinate.latitude, e.nativeEvent.coordinate.longitude)}>
      {pins.map((p) =>
        p.approximate ? (
          <Circle key={p.id} center={{ latitude: p.lat, longitude: p.lng }} radius={1500} fillColor="rgba(31,111,67,0.2)" strokeColor="#1F6F43" />
        ) : (
          <Marker key={p.id} coordinate={{ latitude: p.lat, longitude: p.lng }} title={p.title} onCalloutPress={() => onPinPress?.(p.id)} />
        ),
      )}
    </MapView>
  );
}
