// A9 Advice (FR-A40 to FR-A45, with the loss and weather cards and Listen): `id` is the diagnosis id.
// Short description; "Do this first" cultural steps as numbered cards with their sources; the chemical
// section per chemical_policy (list: CIBRC status per line; consult; none); tuber storage-loss text;
// "Machine translated" when the KB entry is not reviewed in this language.
import { useLocalSearchParams } from 'expo-router';
import { AlertTriangle } from 'lucide-react-native';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import {
  AdviceStep, Banner, ChemicalPanel, ChemicalRow, EmptyState, Header, LossCard, Screen, Text, WeatherCard,
} from '@/src/components';
import { ListenButton } from '@/src/diagnose/Listen';
import { showLoss, showWeather } from '@/src/diagnose/rules';
import { useTaxonomy } from '@/src/diagnose/taxonomy';
import { useDiagnosis } from '@/src/diagnose/useDiagnosis';
import { useI18n } from '@/src/i18n';
import { color, radius } from '@/src/theme';

export default function AdviceScreen() {
  const { t } = useI18n();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data: r, error, reload } = useDiagnosis(id);
  const { taxonomy } = useTaxonomy();

  if (!r) {
    return (
      <Screen>
        <Header />
        {error ? (
          <EmptyState icon={AlertTriangle} title={t('result.loadFailed')} text={t(error.messageKey)}
            action={{ label: t('common.retry'), onPress: reload }} />
        ) : (
          <View style={styles.loading}><ActivityIndicator size="large" color={color.accent} /></View>
        )}
      </Screen>
    );
  }

  const advice = r.status === 'ok' ? r.advice : null;
  const name = r.top[0]?.name ?? '';
  const where = `${t(`crop.${r.crop}`)} · ${t(`organ.${r.organ}`)}`;

  return (
    <Screen>
      <Header label={where} title={name} />
      {!advice ? (
        <EmptyState icon={AlertTriangle} title={t('advice.unavailable')} />
      ) : (
        <>
          {advice.machine_translated ? (
            <Banner tone="notice" text={t('banner.machineTranslated')} />
          ) : null}
          <Text variant="body" color={color.inkSecondary}>{advice.summary}</Text>

          {advice.cultural.length ? (
            <View style={styles.section}>
              <Text variant="sectionTitle" accessibilityRole="header">{t('advice.doFirst')}</Text>
              {advice.cultural.map((s, i) => (
                <AdviceStep key={i} n={i + 1} text={s.text} source={s.source} />
              ))}
            </View>
          ) : null}

          {advice.chemical_policy === 'list' && advice.chemical.length ? (
            <ChemicalPanel title={t('advice.chemicalTitle')}>
              <Text variant="secondary" color={color.accentPaler}>{t('advice.chemicalNote')}</Text>
              {advice.chemical.map((c, i) => <ChemicalRow key={`${c.active}-${i}`} item={c} divider={i > 0} />)}
            </ChemicalPanel>
          ) : (
            <View style={styles.card}>
              <Text variant="sectionTitle" accessibilityRole="header">{t('advice.chemicalTitle')}</Text>
              <Text variant="body">
                {advice.chemical_policy === 'consult' ? t('advice.consult') : t('advice.none')}
              </Text>
            </View>
          )}

          {advice.storage_loss_text ? (
            <View style={styles.card}>
              <Text variant="sectionTitle" accessibilityRole="header">{t('advice.storageTitle')}</Text>
              <Text variant="body">{advice.storage_loss_text}</Text>
            </View>
          ) : null}

          {showLoss(r) ? <LossCard impact={r.impact} /> : null}
          {showWeather(r, taxonomy) ? <WeatherCard weather={r.weather} /> : null}
          <ListenButton result={r} advice={advice} />
        </>
      )}
    </Screen>
  );
}

const styles = StyleSheet.create({
  loading: { paddingVertical: 60, alignItems: 'center' },
  section: { gap: 12 },
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 8 },
});
