// Listen button (FR-A60, FR-A61): outline button with volume-2; tapping again stops (square icon).
// Hidden while the voice list is read and when the phone has no voice for the language.
import { Square, Volume2 } from 'lucide-react-native';
import type { StyleProp, ViewStyle } from 'react-native';
import type { Advice, DiagnosisResult } from '@shared/types';
import { Button } from '../components';
import { useI18n } from '../i18n';
import { speechText, useSpeaker, useVoice } from './speech';

export function ListenButton({ result, advice, style }: {
  result: DiagnosisResult;
  advice: Advice | null;
  style?: StyleProp<ViewStyle>;
}) {
  const { t, lang } = useI18n();
  const voice = useVoice(lang);
  const { speaking, toggle } = useSpeaker(lang, voice);
  if (!voice) return null;
  return (
    <Button
      variant="outline"
      icon={speaking ? Square : Volume2}
      label={speaking ? t('result.stop') : t('result.listen')}
      onPress={() => toggle(speechText(lang, result, advice))}
      style={style}
      testID="listen"
    />
  );
}
