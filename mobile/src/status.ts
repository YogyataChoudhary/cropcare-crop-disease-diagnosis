// Neutral status styles (Design System 2.6) and class helpers shared by components and screens.
import {
  AlertTriangle, Bug, CameraOff, CircleDashed, HelpCircle, ImageOff, Leaf, type LucideIcon,
} from 'lucide-react-native';
import type { Status } from '@shared/types';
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

// /taxonomy does not expose classes.yaml `kind`; these are the `kind: pest` classes (ResultHeader icon).
const PEST_CLASSES = new Set([
  'tomato_leaf_spider_mite', 'potato_leaf_insect_pest', 'maize_leaf_fall_armyworm', 'maize_leaf_grasshopper',
]);

export type ResultKind = 'pest' | 'other';
export function classKind(classId: string | null | undefined): ResultKind {
  return classId && PEST_CLASSES.has(classId) ? 'pest' : 'other';
}
export const KIND_ICON: Record<ResultKind, LucideIcon> = { pest: Bug, other: Leaf };
