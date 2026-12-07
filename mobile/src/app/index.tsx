import { Redirect } from 'expo-router';

import { useAuth } from '@/lib/auth';

// Entry: send each user to their home.
export default function Index() {
  const { user } = useAuth();
  if (!user) return <Redirect href="/login" />;
  if (user.role === 'FARMER') return <Redirect href="/farmer" />;
  if (user.role === 'LANDOWNER') return <Redirect href="/owner" />;
  return <Redirect href="/admin" />;
}
