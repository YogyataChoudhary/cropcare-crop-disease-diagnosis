// Entry redirect (TDD 10.1): server set? language chosen? signed in? -> Diagnose, or the first missing step.
import { Redirect } from 'expo-router';
import { useAuth } from '@/src/auth';
import { useI18n } from '@/src/i18n';
import { useServer } from '@/src/server';

export default function Index() {
  const { url } = useServer();
  const { chosen } = useI18n();
  const { status } = useAuth();
  if (!url) return <Redirect href="/server" />;
  if (!chosen) return <Redirect href="/language" />;
  if (status !== 'signedIn') return <Redirect href="/login" />;
  return <Redirect href="/diagnose" />;
}
