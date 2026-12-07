import { useFocusEffect } from 'expo-router';
import { useCallback, useEffect, useRef, useState } from 'react';

// Loads data when the screen gains focus (including the first time), again whenever `deps` change,
// and on demand via reload().
export function useApi<T>(loader: () => Promise<T>, deps: unknown[] = []) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const loaderRef = useRef(loader);
  useEffect(() => { loaderRef.current = loader; });
  const key = JSON.stringify(deps);

  const load = useCallback(async () => {
    void key; // re-create when deps change
    setLoading(true);
    setError(null);
    try {
      setData(await loaderRef.current());
    } catch (e: any) {
      setError(e?.message || 'Something went wrong');
    } finally {
      setLoading(false);
    }
  }, [key]);

  useFocusEffect(useCallback(() => { load(); }, [load]));
  return { data, error, loading, reload: load, setData };
}
