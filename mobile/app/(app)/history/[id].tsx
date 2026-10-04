// A11 History detail (FR-A71, FR-A72): the stored result rendered by the A8 result view
// (src/diagnose/ResultView: every status variant, "What to do" to the advice screen with the current
// knowledge base, Listen, Refer to expert / Referred), loaded in the app language, plus the expert review
// block when an officer has reviewed it.
import { useLocalSearchParams } from 'expo-router';
import { AlertTriangle } from 'lucide-react-native';
import { ActivityIndicator, StyleSheet, View } from 'react-native';
import { EmptyState, Header, Screen } from '@/src/components';
import { ResultView } from '@/src/diagnose/ResultView';
import { useTaxonomy } from '@/src/diagnose/taxonomy';
import { useDiagnosis } from '@/src/diagnose/useDiagnosis';
import { ReviewBlock } from '@/src/history/ReviewBlock';
import { useI18n } from '@/src/i18n';
import { color } from '@/src/theme';

export default function HistoryDetail() {
  const { t } = useI18n();
  const { id } = useLocalSearchParams<{ id: string }>();
  const { data, error, setData, reload } = useDiagnosis(id);
  const { taxonomy } = useTaxonomy();

  if (!data) {
    return (
      <Screen>
        <Header />
        {error ? (
          <EmptyState icon={AlertTriangle} title={t('history.error.detail')} text={t(error.messageKey)}
            action={{ label: t('common.retry'), onPress: reload, variant: 'outline' }} />
        ) : (
          <View style={styles.loading}>
            <ActivityIndicator size="large" color={color.accent} accessibilityLabel={t('common.loading')} />
          </View>
        )}
      </Screen>
    );
  }
  return (
    <ResultView result={data} taxonomy={taxonomy} onChange={setData}>
      {data.review ? <ReviewBlock review={data.review} /> : null}
    </ResultView>
  );
}

const styles = StyleSheet.create({ loading: { paddingVertical: 60, alignItems: 'center' } });
