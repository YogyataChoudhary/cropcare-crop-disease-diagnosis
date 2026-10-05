export type Lang = 'en' | 'kn' | 'hi' | 'ta';
export type Crop = 'tomato' | 'potato' | 'maize';
export type Organ = 'leaf' | 'tuber';
export type Role = 'farmer' | 'officer';
export type Status = 'ok' | 'uncertain' | 'unknown' | 'not_plant' | 'bad_quality' | 'error';
export type Band = 'healthy' | 'mild' | 'moderate' | 'severe' | 'critical';
export type Evidence = 'strong' | 'moderate' | 'limited';
export type Level = 'district' | 'state' | 'national';

export interface Region { id: number; state: string; district: string; lat: number; lon: number; }
export interface User { id: number; username: string; role: Role; display_name: string;
  language: Lang; region: Region | null; }
export interface LoginResponse { token: string; user: User; }

export type ClassKind = 'fungal' | 'bacterial' | 'viral' | 'pest' | 'abiotic' | 'healthy';
export type WeatherRule = 'late_blight' | 'humid_wet' | 'none';
export interface TaxonomyClass { id: string; crop: Crop; organ: Organ; kind: ClassKind; weather_rule: WeatherRule; healthy: boolean;
  severity: boolean; evidence: Evidence; name: string; }            // name localised to ?lang
export interface Taxonomy { organs: Record<Crop, Partial<Record<Organ, { enabled: boolean }>>>;
  classes: TaxonomyClass[]; }

export interface SoilSnapshot { ph: number; soc_g_kg: number; n_g_kg: number; clay_pct: number;
  sand_pct: number; depth: '0-5cm'; source: 'ISRIC SoilGrids v2.0'; }
export interface Plot { id: number; name: string; crop: Crop; region: Region; area_ha: number;
  lat: number | null; lon: number | null; soil: SoilSnapshot | null;
  last_status: Status | null; last_band: Band | null; last_diagnosis_at: string | null;
  created_at: string; }

export interface Prediction { class_id: string; name: string; prob: number; }

export interface Severity { pct: number; band: Band; lesion_url: string | null; }

export interface SourceRef { key: string; title: string; publisher: string; url: string;
  region: 'india' | 'non_india'; list_date: string | null; }
export interface ChemicalLine { active: string; formulation: string; dose: string;
  phi_days: number | null; cibrc: 'confirmed' | 'not_confirmed'; source: SourceRef;
  cibrc_source: SourceRef | null; }
export interface Advice { class_id: string; summary: string;
  cultural: { text: string; source: SourceRef }[];
  chemical_policy: 'list' | 'consult' | 'none'; chemical: ChemicalLine[];
  machine_translated: boolean; storage_loss_text: string | null; }
export interface KbEntryOfficer extends Advice {        // GET /kb/{id} for officers
  loss: { type: 'yield' | 'quality' | 'storage' | 'none'; cap_pct: number | null;
          slope: number | null; source_text: string | null };
  control_efficacy: number; weather_rule: 'late_blight' | 'humid_wet' | 'none';
  evidence: Evidence; severity: boolean; }

export interface Impact {
  area_ha: number; per_hectare: boolean;
  baseline_kg_ha: number; baseline_level: Level; baseline_years: string; baseline_source: string;
  loss_pct: number; loss_type: 'yield';
  price_per_quintal: number | null; price_level: Level | null; price_date: string | null;
  price_is_seed: boolean;
  kg_lost_untreated: number; rupees_untreated: number | null;
  kg_lost_treated: number | null; rupees_treated: number | null;   // null when efficacy = 0
  treatment_delta_rupees: number | null; control_efficacy: number;
  loss_source: string; }

export interface WeatherDay { date: string; t_max: number; t_min: number; rh_mean: number;
  precip_mm: number; counts: boolean; }
export interface WeatherRisk { rule: 'late_blight' | 'humid_wet'; level: 'low' | 'medium' | 'high';
  days: WeatherDay[]; location_basis: 'gps' | 'plot' | 'district'; source: 'Open-Meteo'; }

export interface Review { verdict: 'confirmed' | 'corrected' | 'new_condition' | 'unusable';
  label_class_id: string | null; label_name: string | null; note: string | null;
  reviewer: string; created_at: string; }

export interface DiagnosisResult {
  id: string; created_at: string; crop: Crop; organ: Organ; region: Region;
  plot_id: number | null; lat: number | null; lon: number | null; lang: Lang;
  status: Status; reason: string | null;
  top: Prediction[];                    // up to 3; empty for not_plant, bad_quality, error
  severity: Severity | null;
  severity_note: 'not_measured_for_class' | 'not_applicable' | null;
  evidence: Evidence | null;            // of top-1 class, status ok only
  image_url: string; thumb_url: string; cam_url: string | null;
  advice: Advice | null;                // status ok only, rendered in ?lang
  impact: Impact | null;
  weather: WeatherRisk | null;
  referred: boolean; review: Review | null; seeded: boolean;
  model_version: string; latency_ms: number;
  scores: { blur: number | null; brightness: number | null; foreground_frac: number | null;   // null: status error before decoding
            plant_prob: number | null; ood_score: number | null; ood_threshold: number | null };
}

export interface DiagnosisListItem { id: string; created_at: string; crop: Crop; organ: Organ;
  region: Region; status: Status; top1: Prediction | null; band: Band | null;
  severity_pct: number | null; thumb_url: string; referred: boolean; reviewed: boolean;
  farmer: string; seeded: boolean; }
export interface Page<T> { items: T[]; page: number; page_size: number; total: number; }

export interface OverviewStats { total: number; by_status: Record<Status, number>;
  by_band: Record<Band, number>; unknown_rate: number;
  top_classes: { class_id: string; name: string; count: number }[];
  pending_reviews: number; expert_agreement: number | null;
  latest: DiagnosisListItem[]; }
export interface MapPoint { region: Region; count: number; dominant_class_id: string | null;
  dominant_class_name: string | null; worst_band: Band | null; unknown_rate: number; }
export interface TrendWeek { week_start: string; by_band: Record<Band, number>;
  unknown: number; total: number; unknown_rate: number | null;   // Data Model 9.3 definition; null for an empty week
  by_class: Record<string, number>; }
export interface ModelReport { eval: unknown /* eval_report.json as-is */;
  accepted_fallbacks: Record<string, { measured: number; action: string; date: string }>;
  expert_agreement: number | null; reviews: number;
  thresholds: Thresholds | null; }   // models/thresholds.json, so the portal can show each score against its gate
export interface Thresholds { blur_min: number; confidence_min: number; plant_min: number; lesion_min: number;
  fg_min: number; ood_method: 'energy'; ood_threshold: Record<string, number>; }

export interface Health { status: 'ok'; model_version: string; tuber_enabled: boolean; }
export type QueueReason = 'referred' | 'unknown' | 'uncertain';
export interface ReviewQueueItem extends DiagnosisListItem { queue_reason: QueueReason;
  top: Prediction[]; cam_url: string | null; image_url: string; }

export interface ApiError { error: { code: string; message: string } }
