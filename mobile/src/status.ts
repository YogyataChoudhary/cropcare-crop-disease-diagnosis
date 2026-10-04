// Neutral status styles (Design System 2.6) and class helpers shared by components and screens.
import {
  AlertTriangle, Bug, CameraOff, CircleDashed, HelpCircle, ImageOff, Leaf, type LucideIcon,
} from 'lucide-react-native';
import type { ClassKind, Status, Taxonomy } from '@shared/types';
import { cachedTaxonomy } from './diagnose/taxonomy';
import { color, neutral } from './theme';

export type NeutralStatus = Exclude<Status, 'ok'>;

export interface StatusStyle { fill: string; ink: string; Icon: LucideIcon; labelKey: string }

export const STATUS_STYLE: Record<NeutralStatus, StatusStyle> = {
  uncertain: { fill: neutral.fill, ink: neutral.ink, Icon: HelpCircle, labelKey: 'status.uncertain' },
  unknown: { fill: neutral.fill, ink: neutral.ink, Icon: CircleDashed, labelKey: 'status.unknown' },
  not_plant: { fill: color.surface, ink: color.ink, Icon: ImageOff, labelKey: 'status.not_plant' },
  bad_quality: { fill: color.surface, ink: color.ink, Icon: CameraOff, labelKey: 'status.bad_quality' },
  error: { fill: color.surface, ink: color.ink, Icon: AlertTriangle, labelKey: 'status.error' },
};

export type ResultKind = 'pest' | 'other';

/**
 * Icon kind for a named result without severity, from the /taxonomy `kind` (ClassKind). Pass the taxonomy
 * when you have it; otherwise the last one loaded by src/diagnose/taxonomy.ts is used.
 */
export function classKind(classId: string | null | undefined, taxonomy?: Taxonomy | null): ResultKind {
  const tax = taxonomy ?? cachedTaxonomy();
  const kind: ClassKind | undefined = classId ? tax?.classes.find((c) => c.id === classId)?.kind : undefined;
  return kind === 'pest' ? 'pest' : 'other';
}
export const KIND_ICON: Record<ResultKind, LucideIcon> = { pest: Bug, other: Leaf };
