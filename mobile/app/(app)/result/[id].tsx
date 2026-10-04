// A8 Result (FR-A30 to FR-A38, FR-A50 to FR-A56, FR-A60, FR-A72): every status variant is in
// src/diagnose/ResultView. This route loads the diagnosis (cached upload response or GET /diagnoses/{id}).
import { useLocalSearchParams } from 'expo-router';
import { AlertTriangle } from 'lucide-react-native';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { EmptyState, Header, Screen } from '@/src/components';
import { ResultView } from '@/src/diagnose/ResultView';
import { useTaxonomy } from '@/src/diagnose/taxonomy';
import { useDiagnosis } from '@/src/diagnose/useDiagnosis';
import { useI18n } from '@/src/i18n';
import { color } from '@/src/theme';

export default function ResultScreen() {
  const { t } = useI18n();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data, error, setData, reload } = useDiagnosis(id);
  const { taxonomy } = useTaxonomy();

  if (!data) {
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
  return <ResultView result={data} taxonomy={taxonomy} onChange={setData} />;
}

const styles = StyleSheet.create({ loading: { paddingVertical: 60, alignItems: 'center' } });
