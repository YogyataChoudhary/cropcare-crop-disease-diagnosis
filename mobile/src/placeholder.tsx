// Placeholder for routes reserved for later phase 5 work. Replace the route file's content; do not
// import this from finished screens.
import { router, type Href } from 'expo-router';
import { Hammer } from 'lucide-react-native';
import { Button, EmptyState, Header, Screen } from './components';
import { useI18n } from './i18n';

export function ComingSoon({ title, back = true, links = [] }: {
  title: string;
  back?: boolean;
  /** Dev entry points to other reserved routes. */
  links?: { label: string; href: Href }[];
}) {
  const { t } = useI18n();
  return (
    <Screen edges={back ? ['top', 'bottom'] : ['top']}>
      <Header title={title} onBack={back ? undefined : null} />
      <EmptyState icon={Hammer} title={t('common.comingSoon.title')} text={t('common.comingSoon.body')} />
      {links.map((l) => (
        <Button key={l.label} label={l.label} variant="outline" onPress={() => router.push(l.href)} />
      ))}
    </Screen>
  );
}
