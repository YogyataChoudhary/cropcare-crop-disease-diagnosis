// A8 result, one layout per status (FR-A30 to FR-A38, FR-A50 to FR-A56, FR-A60, FR-A72; Design System 6.1).
//  ok, measured severity : band header, severity meter, photo | lesions | heatmap, top-3, What to do, loss,
//                          weather, Listen + Refer, evidence note, meta
//  ok, not measured      : surface header with kind icon, "Severity is not measured", no band chip, no loss card
//  ok, healthy           : sage "Looks healthy", photo | heatmap, prevention tips from the KB, no loss card
//  uncertain             : neutral "Not sure", top-3, no treatment; Retake (primary) and Refer
//  unknown               : neutral "We don't know this one", already referred ("has reviewed" once a review exists)
//  not_plant             : "This does not look like a plant", tip, Retake
//  bad_quality           : one reason and one fix per reason code, Retake only
//  error                 : "Something went wrong on the server", Retry; no technical detail
// Also usable for a stored result (history detail): pass `children` for extra blocks (expert review).
import { router } from 'expo-router';
import { Camera, Check, Leaf as LeafIcon } from 'lucide-react-native';
import { useState, type ReactNode } from 'react';
import { StyleSheet, View } from 'react-native';
import type { DiagnosisResult, Taxonomy } from '@shared/types';
import { api, toApiError } from '../api';
import {
  AdviceStep, Banner, Button, Header, ImageView, LossCard, PredictionList, ResultHeader, Screen, SeverityMeter,
  Text, WeatherCard,
} from '../components';
import { useI18n } from '../i18n';
import { classKind } from '../status';
import { color, radius } from '../theme';
import { flow } from './flow';
import { ListenButton } from './Listen';
import { hasMeasuredSeverity, isHealthy, retake, retryUpload, showLoss, showWeather } from './rules';

export interface ResultViewProps {
  result: DiagnosisResult;
  taxonomy: Taxonomy | null;
  /** Called with the updated result after Refer. */
  onChange?: (r: DiagnosisResult) => void;
  /** Extra blocks under the header block (for example the expert review in history). */
  children?: ReactNode;
}

export function ResultView({ result: r, taxonomy, onChange, children }: ResultViewProps) {
  const { t } = useI18n();
  const top1 = r.top[0] ?? null;

  const header = (() => {
    switch (r.status) {
      case 'ok':
        if (isHealthy(r)) {
          return <ResultHeader status="ok" crop={r.crop} organ={r.organ} healthy name={t('result.healthy.title')}
            confidence={top1?.prob} />;
        }
        return <ResultHeader status="ok" crop={r.crop} organ={r.organ} name={top1?.name ?? ''}
          band={hasMeasuredSeverity(r) ? r.severity!.band : null} kind={classKind(top1?.class_id, taxonomy)}
          confidence={top1?.prob} />;
      case 'uncertain':
        return <ResultHeader status="uncertain" crop={r.crop} organ={r.organ} name={t('status.uncertain')} />;
      case 'unknown':
        return <ResultHeader status="unknown" crop={r.crop} organ={r.organ} name={t('result.unknown.title')} />;
      case 'not_plant':
        return <ResultHeader status="not_plant" crop={r.crop} organ={r.organ} name={t('result.not_plant.title')} />;
      case 'bad_quality':
        return <ResultHeader status="bad_quality" crop={r.crop} organ={r.organ} name={badTitle(t, r)} />;
      default:
        return <ResultHeader status="error" crop={r.crop} organ={r.organ} name={t('result.error.title')} />;
    }
  })();

  const footer = (() => {
    switch (r.status) {
      case 'uncertain':
        return (
          <>
            <Button label={t('result.retake')} icon={Camera} onPress={() => retake(r)} testID="retake" />
            <ReferAction result={r} onChange={onChange} variant="outline" />
          </>
        );
      case 'not_plant':
      case 'bad_quality':
        return <Button label={t('result.retake')} icon={Camera} onPress={() => retake(r)} testID="retake" />;
      case 'error':
        return <Button label={t('common.retry')} onPress={() => retryUpload(r)} testID="retry" />;
      default:
        return undefined;
    }
  })();

  return (
    <Screen footer={footer}>
      <Header />
      {header}
      {children}
      <Body result={r} taxonomy={taxonomy} onChange={onChange} />
    </Screen>
  );
}

function badTitle(t: (k: string) => string, r: DiagnosisResult): string {
  const reason = r.reason ?? 'blurry';
  if (reason === 'no_subject' && r.organ === 'tuber') return t('result.bad.title.no_subject.tuber');
  return t(`result.bad.title.${reason}`);
}

function badFix(t: (k: string) => string, r: DiagnosisResult): string {
  const reason = r.reason ?? 'blurry';
  if (r.organ === 'tuber' && (reason === 'no_subject' || reason === 'too_bright')) {
    return t(`result.bad.fix.${reason}.tuber`);
  }
  return t(`result.bad.fix.${reason}`);
}

function Body({ result: r, taxonomy, onChange }: Omit<ResultViewProps, 'children'>) {
  const { t } = useI18n();
  const meta = (
    <Text variant="meta" color={color.inkMuted}>
      {`${t('result.model', { version: r.model_version })} · ${r.lat != null ? t('result.locationAttached') : t('result.locationNotAttached')}`}
    </Text>
  );

  switch (r.status) {
    case 'ok': {
      const healthy = isHealthy(r);
      const advice = r.advice;
      return (
        <>
          {healthy ? null : <SeverityMeter pct={hasMeasuredSeverity(r) ? r.severity!.pct : null}
            band={r.severity?.band} note={r.severity_note} />}
          <ImageView photo={r.image_url} lesions={healthy ? null : r.severity?.lesion_url} heatmap={r.cam_url} />
          {healthy ? (
            <View style={styles.card}>
              <View style={styles.cardTitle}>
                <LeafIcon size={24} color={color.sageDark} strokeWidth={2.25} />
                <Text variant="sectionTitle" style={styles.flex} accessibilityRole="header">{t('result.healthy.tipsTitle')}</Text>
              </View>
              {advice ? <Text variant="body" color={color.inkSecondary}>{advice.summary}</Text> : null}
              {(advice?.cultural ?? []).map((s, i) => (
                <AdviceStep key={i} n={i + 1} text={s.text} source={s.source} style={styles.innerStep} />
              ))}
            </View>
          ) : (
            <>
              <Section title={t('result.topTitle')}><PredictionList items={r.top} /></Section>
              <Button label={t('result.whatToDo')} testID="what-to-do"
                onPress={() => router.push({ pathname: '/advice/[id]', params: { id: r.id } })} />
              {showLoss(r) ? <LossCard impact={r.impact} /> : null}
              {showWeather(r, taxonomy) ? <WeatherCard weather={r.weather} /> : null}
            </>
          )}
          <View style={styles.actions}>
            <ListenButton result={r} advice={advice} style={styles.listen} />
            <ReferAction result={r} onChange={onChange} variant="text" />
          </View>
          {r.evidence === 'limited' ? <Banner tone="notice" text={t('banner.evidenceLimited')} /> : null}
          {meta}
        </>
      );
    }
    case 'uncertain':
      return (
        <>
          <Text variant="body" color={color.inkSecondary}>{t('result.uncertain.body')}</Text>
          <Section title={t('result.topTitle')}><PredictionList items={r.top} /></Section>
          <ImageView photo={r.image_url} heatmap={r.cam_url} />
          {meta}
        </>
      );
    case 'unknown':
      return (
        <>
          <Text variant="body" color={color.inkSecondary}>
            {r.review ? t('result.unknown.bodyReviewed') : t('result.unknown.body')}
          </Text>
          <ReferAction result={r} onChange={onChange} variant="text" />
          <ImageView photo={r.image_url} heatmap={r.cam_url} />
          <Button label={t('result.again')} icon={Camera} variant="outline" onPress={() => retake(r)} />
          {meta}
        </>
      );
    case 'not_plant':
      return (
        <>
          <Tip label={t('result.tipLabel')}
            text={r.organ === 'tuber' ? t('result.not_plant.tipTuber') : t('result.not_plant.tipLeaf')} />
          <ImageView photo={r.image_url} />
          {meta}
        </>
      );
    case 'bad_quality':
      return (
        <>
          <Tip label={t('result.bad.fixLabel')} text={badFix(t, r)} />
          <ImageView photo={r.image_url} />
          {meta}
        </>
      );
    default:
      return (
        <>
          <Text variant="body" color={color.inkSecondary}>{t('result.error.body')}</Text>
          {meta}
        </>
      );
  }
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <View style={styles.section}>
      <Text variant="sectionTitle" accessibilityRole="header">{title}</Text>
      {children}
    </View>
  );
}

/** One fix, large (FR-A35, FR-A36). */
function Tip({ label, text }: { label: string; text: string }) {
  return (
    <View style={styles.tip} accessible accessibilityLabel={`${label}. ${text}`}>
      <Text variant="label" color={color.accentDeep}>{label}</Text>
      <Text variant="tile">{text}</Text>
    </View>
  );
}

/** Refer to expert (FR-A72): text or outline button; "Referred" with a check once done (unknown: always). */
export function ReferAction({ result: r, onChange, variant }: {
  result: DiagnosisResult;
  onChange?: (r: DiagnosisResult) => void;
  variant: 'text' | 'outline';
}) {
  const { t } = useI18n();
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState<string | null>(null);
  if (r.referred || r.review) {
    const head = r.review ? t('result.reviewed') : t('result.referred');
    const note = r.review ? t('result.reviewedNote') : t('result.referredNote');
    return (
      <View style={styles.referred} accessible accessibilityLabel={`${head}. ${note}`}
        testID="referred">
        <View style={styles.referredHead}>
          <Check size={22} color={color.sageDark} strokeWidth={2.25} />
          <Text variant="rowTitle" color={color.sageDark}>{head}</Text>
        </View>
        <Text variant="meta" color={color.inkSecondary}>{note}</Text>
      </View>
    );
  }
  const refer = async () => {
    setBusy(true);
    setFailed(null);
    try {
      const updated = await api.refer(r.id);
      const next = { ...r, referred: updated.referred };
      if (flow.get().result?.id === r.id) flow.set({ result: next });
      onChange?.(next);
    } catch (e) {
      setFailed(t(toApiError(e).messageKey));
    } finally {
      setBusy(false);
    }
  };
  return (
    <View style={variant === 'text' ? styles.referText : undefined}>
      <Button label={t('result.refer')} variant={variant} loading={busy} onPress={refer} testID="refer" />
      {failed ? <Text variant="meta" color={color.accentDeep}>{failed}</Text> : null}
    </View>
  );
}

const styles = StyleSheet.create({
  flex: { flex: 1 },
  section: { gap: 12 },
  card: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 12 },
  cardTitle: { flexDirection: 'row', alignItems: 'center', gap: 10 },
  innerStep: { backgroundColor: color.ground },
  actions: { flexDirection: 'row', flexWrap: 'wrap', alignItems: 'center', gap: 10 },
  listen: { flexGrow: 1 },
  referText: { flexShrink: 1 },
  referred: { gap: 2, paddingVertical: 4 },
  referredHead: { flexDirection: 'row', alignItems: 'center', gap: 8 },
  tip: { backgroundColor: color.surface, borderRadius: radius.cardLg, padding: 22, gap: 8 },
});
