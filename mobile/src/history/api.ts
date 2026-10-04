// History data access (FR-A70). GET /diagnoses with `lang` so class names follow the app language even
// before the profile PATCH from a language change has landed (the server otherwise uses the profile
// language). `api.diagnoses` in src/api.ts has no `lang` in its query type, so this calls `request`.
import type { Crop, DiagnosisListItem, Lang, Page, Status } from '@shared/types';
import { request } from '../api';

export const HISTORY_PAGE_SIZE = 20;

export interface HistoryFilters { crop: Crop | null; status: Status | null }

export function fetchHistoryPage(
  filters: HistoryFilters, page: number, lang: Lang, signal?: AbortSignal,
): Promise<Page<DiagnosisListItem>> {
  return request<Page<DiagnosisListItem>>('/diagnoses', {
    query: {
      crop: filters.crop, status: filters.status, sort: 'created_desc', page, page_size: HISTORY_PAGE_SIZE, lang,
    },
    signal,
  });
}
