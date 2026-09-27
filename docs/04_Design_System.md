# CropCare: Design System

Version 1.0 · 26 Sep 2026 · Applies to the farmer app (React Native) and the officer portal (React web)

The visual language is warm and earthy: a cream ground, terracotta for action and severity, and sage for health. It is built for farmers reading in four scripts, often outdoors, and for officers scanning data at a desk. The palette and type feel are carried over from the team's CropCare design bundle; components and states are defined here for this project's scope.

---

## 1. Principles

1. **Severity is a measured number, shown as a colour.** The five band pairs mean severity. The only other permitted uses are labelled intensity scales that are read the same way (low to high): the 3-step weather risk chip, the unknown-rate map toggle and the confusion-matrix ramp. Each always carries its own legend or label. Band colours are never used for decoration.
2. **"Not known" is not a severity.** Uncertain, unknown, not a plant and bad quality render in neutral colours, never in band colours.
3. **Every figure carries its label and source.** A number never stands alone.
4. **Big and calm.** Large touch targets, one primary action per screen, no dense chrome.
5. **Scripts first.** Every layout must hold Kannada, Hindi and Tamil text, which runs 20% to 40% longer than English, without clipping.
6. **Colour is never the only signal.** Bands and statuses always have a text label.

---

## 2. Colour

Tokens live in `shared/tokens.ts` and are the only colour values allowed in code.

### 2.1 Ground and ink

| Token | Hex | Use |
|---|---|---|
| `ground` | `#f5ead8` | App and portal background |
| `surface` | `#ebddc5` | Cards, list rows, inputs, nav rail |
| `surfacePressed` | `#dcd3c4` | Pressed or hover on surface; neutral status fill |
| `ink` | `#201e1d` | Primary text; dark button fill |
| `inkHover` | `#2e2b25` | Dark button hover (web) |
| `inkSecondary` | `#474238` | Body text |
| `inkMuted` | `#645c50` | Captions, metadata, sources |
| `inkFaint` | `#a19786` | Disabled icons and inactive sort arrows only (never text) |
| `cameraDark` | `#1d1b20` | Framing guide and photo viewer ground |
| `onDark` | `#eee7db` | Text on `cameraDark` |

### 2.2 Accent (terracotta)

| Token | Hex | Use |
|---|---|---|
| `accent` | `#c67139` | Primary button, selected tile outline, active tab, links on dark |
| `accentHover` | `#b2622d` | Primary button pressed or hover |
| `accentDeep` | `#8c491a` | Small labels on ground; link text; severe band fill |
| `accentDeepest` | `#402310` | Critical band fill; advice panel ground; band plate border |
| `accentInk` | `#643312` | Text on the mild band |
| `accentMid` | `#f6a06b` | Moderate band fill |
| `accentPale` | `#ffe1d0` | Mild band fill; text on severe |
| `accentPaler` | `#ffc6a5` | Text on critical; labels on `accentDeepest` |

### 2.3 Sage (health and positive)

| Token | Hex | Use |
|---|---|---|
| `sageDeep` | `#272e1b` | Text on `sagePale` |
| `sageInk` | `#3d472b` | Text on the healthy band |
| `sageDark` | `#56633f` | Healthy result header; positive figures ("You could save") |
| `sage` | `#728157` | Toggle on-state; "Connected" indicator |
| `sageLight` | `#aebf92` | Calibration bars (portal) |
| `sagePale` | `#e1eecc` | Healthy band fill; info banners; map land tint |
| `sagePalest` | `#f0fae1` | Text on `sageDark` |

### 2.4 Lines and scrims

| Token | Value | Use |
|---|---|---|
| `lineInsideCard` | `rgba(32,30,29,0.14)` | Dividers inside cards |
| `lineTableRow` | `rgba(32,30,29,0.08)` | Between table rows |
| `lineTableHeader` | `rgba(32,30,29,0.20)` | Under table headers |
| `lineControl` | `rgba(32,30,29,0.22)` | Outlined buttons and input borders |
| `lineOnDark` | `rgba(245,234,216,0.20)` | Dividers on `accentDeepest` and `cameraDark` |
| `scrimPhoto` | `rgba(32,30,29,0.50)` | Behind text on photos |

Alpha is used only for lines and scrims, never for band fills.

### 2.5 Severity bands

| Band | Range | Fill | Text on fill | Contrast |
|---|---|---|---|---|
| Healthy | 0% | `sagePale` `#e1eecc` | `sageInk` `#3d472b` | 8.11 |
| Mild | 1 to 10% | `accentPale` `#ffe1d0` | `accentInk` `#643312` | 8.37 |
| Moderate | 11 to 25% | `accentMid` `#f6a06b` | `accentDeepest` `#402310` | 6.93 |
| Severe | 26 to 50% | `accentDeep` `#8c491a` | `accentPale` `#ffe1d0` | 5.49 |
| Critical | 51 to 100% | `accentDeepest` `#402310` | `accentPaler` `#ffc6a5` | 9.46 |

Rules:

- Pairs are fixed. Never put one band's text colour on another band's fill.
- A band-coloured shape sitting on `ground` (map circles, chart bars, meter segments) gets a 2 px `accentDeepest` border or sits in an `accentDeepest` gutter, so pale bands stay visible.
- Band fills are always solid.

### 2.6 Status states (outside the band scale)

| Status | Fill | Text | Icon (Lucide) | Label key |
|---|---|---|---|---|
| uncertain | `surfacePressed` | `inkSecondary` | `help-circle` | `status.uncertain` "Not sure" |
| unknown | `surfacePressed` | `inkSecondary` | `circle-dashed` | `status.unknown` "Not known" |
| not_plant | `surface` | `ink` | `image-off` | `status.not_plant` "Not a plant" |
| bad_quality | `surface` | `ink` | `camera-off` | `status.bad_quality` "Retake photo" |
| error | `surface` | `ink` | `alert-triangle` | `status.error` "Server problem" |

Sorting: bands worst first, then uncertain, unknown, not_plant, bad_quality, error as their own groups.

### 2.7 Contrast (WCAG 2.1, computed)

| Pair | Ratio | Allowed use |
|---|---|---|
| `ink` on `ground` | 13.95 | Any text |
| `inkSecondary` on `ground` | 8.38 | Any text |
| `inkMuted` on `ground` | 5.53 | Any text |
| `inkMuted` on `surface` | 4.92 | Any text |
| `accentDeep` on `ground` | 5.72 | Any text, links |
| `ground` on `accent` | 3.03 | **Large text only**: button labels at 20 px weight 700 |
| `ink` on `accent` | 4.60 | Any text on accent |
| `ground` on `ink` | 13.95 | Any text |
| `inkSecondary` on `surfacePressed` | 6.73 | Any text |
| `sagePalest` on `sageDark` | 5.99 | Any text |
| `ground` on `accentDeepest` | 12.04 | Any text |
| `onDark` on `cameraDark` | 13.89 | Any text |
| `accent` on `ground` | 3.03 | Large display text only (wordmark, 24 px+) |
| `inkFaint` on `ground` | 2.42 | Never text |

---

## 3. Typography

### 3.1 Families

| Role | Latin + Devanagari | Kannada | Tamil |
|---|---|---|---|
| Display (headings, buttons, figures) | Baloo 2 (500, 600, 700) | Baloo Tamma 2 (500, 600, 700) | Noto Sans Tamil (600, 700) |
| Body | Noto Sans (400, 600, 700) + Noto Sans Devanagari | Noto Sans Kannada (400, 600, 700) | Noto Sans Tamil (400, 600, 700) |

- App: loaded with `@expo-google-fonts/*` in `_layout.tsx` via `useFonts({...})`, registering each weight listed in section 10 (for example `Baloo2_700Bold`, `NotoSansKannada_400Regular`). Components never set `fontWeight` for custom fonts; they call `headingFamily(lang, weight)` or `bodyFamily(lang, weight)`, which return the exact registered family name.
- Portal: Google Fonts CSS for Baloo 2 and Noto Sans only (English UI). Indic fonts load only where farmer-entered names or KB text appear.

### 3.2 Scales

**App (dp):**

| Style | Size | Weight | Family | Line height |
|---|---|---|---|---|
| wordmark | 44 | 700 | display | normal |
| screenTitle | 30 | 600 | display | normal |
| resultName | 34 | 700 | display | normal |
| figure | 44 | 700 | display | normal |
| tile | 26 | 600 | display | normal |
| button | 20 | 700 | display | normal |
| sectionTitle | 22 | 600 | display | normal |
| rowTitle | 18 | 600 | body | 1.35 |
| body | 16 | 400 | body | 1.6 |
| secondary | 15 | 400 | body | 1.55 |
| meta | 14 | 400 | body | 1.5 |
| label | 13 | 600 | body, uppercase in Latin only, letter-spacing 0.1em | 1.4 |
| micro | 12 | 400 | body | 1.3 |

**Portal (px):**

| Style | Size | Weight | Family |
|---|---|---|---|
| screenTitle | 32 | 600 | display |
| panelTitle | 21 | 600 | display |
| kpi | 46 | 700 | display |
| figure | 34 | 700 | display |
| rowTitle | 16 | 600 | body |
| cell | 15 | 400 | body |
| meta | 14 | 400 | body |
| columnHeader | 11 | 600 | body, uppercase, 0.1em |
| chip | 12 | 600 | body |

### 3.3 Indic script rules

1. Display styles use `lineHeight: undefined` in React Native and `line-height: normal` on the web. A fixed ratio clips Kannada and Tamil marks above and below the line.
2. Uppercase and letter-spacing apply to Latin text only. For kn, hi and ta the `label` style drops `textTransform` and `letterSpacing`.
3. No text container has a fixed height. Buttons use `minHeight` and wrap to 2 lines if needed.
4. Tamil display text is 1 step smaller (tile 24, resultName 30) because Noto Sans Tamil runs wide.
5. Numbers use Western digits with Indian grouping in all languages (`en-IN`): ₹1,25,000.

### 3.4 Copy style

- Short, plain sentences in the second person: "Remove and destroy the affected leaves."
- Condition names as used by TNAU in English; local names in the other languages.
- No exclamation marks, no emoji, no jargon without a gloss ("PHI" is written "Wait before harvest").
- Units: kg, ha, ₹, %, °C, mm. Severity is always "% of leaf area affected", never an adjective alone.

---

## 4. Space, shape, elevation

| Token group | Values |
|---|---|
| Space scale | 2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 30, 34, 46 |
| App screen padding | 24 horizontal, 20 top below the header |
| Portal padding | 30 vertical, 34 horizontal; 22 gap between panels |
| Radius | pill 999 (buttons, chips, inputs); cardLg 28 (panels, result cards); card 24 (list rows); tile 24 (crop and language tiles); thumb 16 (thumbnails); strip 10 (trend bars) |
| Elevation | One shadow only, on the portal page shell: `0 18px 48px rgba(46,43,37,0.18)`. Cards separate by fill, not shadow. App bottom sheets use the native equivalent (`elevation: 8`) |
| Selection | 3 px `accent` inset outline on the selected tile or row (`outline-offset: -3px`) |
| Focus (web) | 3 px `accentDeep` outline with 2 px offset on every focusable element |

### 4.1 Touch targets

| Element | Minimum height |
|---|---|
| App primary and secondary button | 60 |
| App list row | 66 |
| App settings row | 72 |
| App tab bar item | 58 |
| App tile (crop, language) | 72 |
| Portal button | 44 |
| Portal table row | 52 |

---

## 5. Iconography and imagery

- Lucide icons (`lucide-react-native` in the app, `lucide-react` in the portal). Stroke width 2.25 in the app, 1.9 in the portal. Sizes: 24 in the app, 20 in the portal.
- Icon set: camera, image, leaf, sprout, bug, map-pin, history, layout-grid, settings, volume-2, square (stop), check, x, help-circle, circle-dashed, image-off, camera-off, alert-triangle, cloud-rain, thermometer, droplets, book-open, external-link, chevron-left, chevron-right, chevron-down, search, filter, download, layout-dashboard, map, trending-up, inbox, table, gauge, library, log-out, plus, pencil, trash-2.
- Crop tile images: one photograph per crop from the training set (PlantVillage healthy leaf for each crop), cropped square, `radius.thumb`.
- Framing guide illustrations: simple line drawings (2 px `onDark` strokes) of one leaf filling a frame and one tuber on a plain surface, drawn in `react-native-svg`.

---

## 6. App components

Each component lives in `mobile/src/components/` and uses only tokens.

| Component | Anatomy and states | Spec |
|---|---|---|
| Button | primary, secondary, outline, text; pressed, disabled, loading | Pill, min height 60, horizontal padding 24, label `button` style. Primary: fill `accent`, label `ground` weight 700, pressed `accentHover`. Secondary: fill `ink`, label `ground`. Outline: 1.5 px `lineControl`, label `ink`. Text: label `accentDeep`, underlined. Disabled: 40% opacity. Loading: spinner replaces the icon, label kept |
| Tile | default, selected | `surface` fill, radius 24, min height 72, padding 14; optional 64 px thumbnail at left; label `tile`. Selected: 3 px `accent` inset outline |
| Field | default, focused, error | Label `meta` in `inkMuted` above; input on `surface`, pill radius, height 56, padding 18, text `body`; focused border 2 px `accent`; error text `meta` in `accentDeep` with `alert-triangle` 16 |
| Select | closed, open sheet | Looks like Field with `chevron-down`. Opens a full-height bottom sheet with a search Field and a list of ListRows |
| ListRow | default, pressed | `surface`, radius 24, min height 66, padding 16; leading thumbnail or icon; title `rowTitle`; meta `meta`; trailing chip or chevron |
| Chip | neutral, band, status, confidence, filter | Pill, height 30, padding 12, 13 px text. Band chip uses the band pair. Status chip uses 2.6. Confidence chip: `ground` fill, `ink` text, "87% sure", readable on every header colour. Filter chip (history filters): min height 48, `surface` fill, selected `ink` fill with `ground` text |
| ResultHeader | by status | Full-width block, radius 28, padding 22. Shows crop · organ `label`, name `resultName`, confidence chip. Disease with measured severity: fill = band fill, text = band text. Named result without severity (insect and mite damage, systemic conditions, tuber disease): `surface` fill, `ink` text, with a 28 px kind icon (`bug` for pests, `leaf` otherwise). Healthy: `sageDark` fill, `sagePalest` text. Neutral statuses: 2.6 fill and text with the status icon at 28 |
| SeverityMeter | 5 segments | Horizontal bar of 5 equal-width segments in band fills inside a 2 px `accentDeepest` gutter, radius 10. Segment ranges: healthy 0, mild 1 to 10, moderate 11 to 25, severe 26 to 50, critical 51 to 100. A triangular marker in `ink` sits above the measured band's segment, positioned linearly within that segment's range (for example 34% sits at (34 - 26) ÷ (50 - 26) = 33% of the severe segment). Below: figure `figure` + "% of leaf area affected" `secondary` |
| ImageView | photo, lesions, heatmap | Photo at full width, radius 28; segmented control below (Photo, Lesions, Heatmap); tapping the image opens a full-screen viewer on `cameraDark` with pinch zoom |
| PredictionList | top-3 | 3 rows: name `rowTitle`, probability bar (height 8, `accent` on `surfacePressed`, radius pill) and % at right |
| AdviceStep | numbered | `surface` card, radius 24, padding 18; 34 px `accent` circle with the number in `ground` weight 700; text `body`; source line below |
| ChemicalRow | inside the advice panel | Panel fill `accentDeepest`, radius 28. Each row: active ingredient `rowTitle` in `ground`, formulation and dose `secondary` in `accentPaler`, "Wait before harvest: 10 days" `meta`; `not_confirmed` rows add a note in `accentPale` with `alert-triangle` |
| SourceLine | | `book-open` 16 + source title `meta` in `inkMuted`, `external-link` 14; "(international guidance)" appended for non-India |
| LossCard | | `surface`, radius 28. Title `sectionTitle` + "illustrative" chip. Rows "If untreated" and "If treated now" with `kg · ₹` in `figure`-small (28, 700); "You could save ₹Z" in `sageDark` weight 700; expander "How is this calculated?" |
| WeatherCard | low, medium, high | `surface`, radius 28. Risk chip: low `sagePale`/`sageInk`, medium `accentPale`/`accentInk`, high `accentDeep`/`accentPale`, each with text. These reuse band pairs as a 3-step risk scale and are always labelled "risk". 3 day columns: date, `thermometer` max/min, `droplets` RH, `cloud-rain` mm; a column that counts toward risk gets a 2 px `accentDeep` underline |
| Banner | info, notice | Info: `sagePale` fill, `sageDeep` text. Notice (evidence limited, machine translated): `surfacePressed` fill, `inkSecondary` text. Radius 20, padding 14, icon 20 |
| EmptyState | | Centred 48 icon in `inkMuted`, `sectionTitle`, `secondary` text, optional button |
| TabBar | 4 tabs | Height 72 (item 58), fill `surface`, top border `lineInsideCard`; active tab icon and label `accentDeep` with a 4 px `accent` pill indicator above the icon; inactive `inkMuted` |
| Header | back + title | Back button: 48 px `surface` circle with `chevron-left`; title `screenTitle` |
| FramingGuide | leaf, tuber | Full-screen `cameraDark`; illustration 240 px; title 23/600 `onDark`; 3 tips `secondary` `onDark`; primary "Take photo" (fill `ground`, label `ink`, `camera` icon) and outline "Choose from gallery" (border `lineOnDark`, label `onDark`) |
| Analysing | | Photo radius 28 at 70% screen width; pulsing ring 34 px (4 px `accent`, transparent top, 1.1 s ease-in-out opacity 0.3 to 1); text `screenTitle` "Checking your photo" |

### 6.1 Result screen layout (disease, status ok)

```
Header (back, crop · plant part)
ResultHeader            band fill, name, "87% sure"
SeverityMeter           34% of leaf area affected · Severe
ImageView               Photo | Lesions | Heatmap
PredictionList          top 3
Button primary          "What to do"
LossCard
WeatherCard
Row: Button outline "Listen" (volume-2) · Text button "Refer to expert"
Banner (only if evidence limited)
meta: "Model 2026.10.1 · Location attached"
```

---

## 7. Portal components

| Component | Spec |
|---|---|
| Shell | Nav rail 72 px wide, `surface`, full height; icons 20 with a 12 px `inkSecondary` label below; active item on `surfacePressed` with a 4 px `accent` bar at left. Main area `ground`, padding 30/34. Top bar: screen title `screenTitle`, global FilterBar at right |
| FilterBar | Pill selects (height 40, `surface`) for crop, plant part, date range, state, district; "Clear" text button |
| Panel | `surface`, radius 28, padding 24, title `panelTitle`, optional action at right |
| KPI tile | Panel variant: label `columnHeader`, figure `kpi`, delta or note `meta` |
| Table | Header `columnHeader` in `inkMuted`, border `lineTableHeader`; rows 52 px, border `lineTableRow`, hover `rgba(32,30,29,0.04)`; thumbnails 40 px radius 10; numeric columns right-aligned with tabular figures |
| ReviewCard | Two images side by side (photo, heatmap) 360 px each, radius 20; metadata list; top-3 with bars; action row: Confirm (primary), Correct (Select + secondary), New condition (outline, opens note Field), Unusable (text) |
| ImageCompare | Same as the app ImageView with tabs Photo, Lesions, Heatmap |
| Legend | Band chips in order with ranges; neutral statuses separated by a divider |

---

## 8. Data visualisation

### 8.1 Colour use

| Chart | Encoding |
|---|---|
| Diagnoses by band | Band fills in band order, 2 px `accentDeepest` gutters between stacked segments |
| Unknown rate | Single line, 2.5 px `inkSecondary`, points 4 px; area not filled |
| Condition counts | Single hue bars in `accent`; the selected condition in `accentDeep` |
| Per-class F1 | Bars in `sageDark` for strong evidence, `sage` for moderate, `sageLight` for limited; a dashed `accentDeep` line at the target |
| Reliability diagram | Bars `sageLight`, diagonal reference 1.5 px dashed `inkMuted` |
| Confusion matrix | Cell fill from `ground` (0) to `accentDeep` (max of row, row-normalised) in 5 steps: `#f5ead8`, `#ffe1d0`, `#f6a06b`, `#c67139`, `#8c491a`. Text is `ink` on the first four steps (lowest contrast 4.60 on `#c67139`) and `ground` on `#8c491a` (5.72) |

Axes: 1 px `lineTableHeader`; tick labels `meta` in `inkMuted`; gridlines `lineTableRow` on the value axis only. Tooltips: `ink` fill, `ground` text, radius 12, padding 10.

A week with no samples is drawn as a gap with a `surfacePressed` placeholder, never as zero.

### 8.2 Map

- Base: OpenStreetMap tiles with a CSS filter `sepia(0.25) saturate(0.7)` so the base matches the cream ground.
- District circles: fill = worst band; border 2 px `accentDeepest`; radius 6 + 4 × √count px, capped at 30.
- Unknown-rate toggle: fill by unknown rate in 5 steps, each with its legend label: 0 to 5% `#e1eecc`, 5 to 10% `#ffe1d0`, 10 to 20% `#f6a06b`, 20 to 40% `#c67139`, 40 to 100% `#8c491a` (lower edge inclusive).
- The legend always shows below the map.

### 8.3 Image overlays

| Overlay | Rendering |
|---|---|
| Lesions | Lesion pixels filled `accentMid` at 45% opacity, lesion contours 2 px `accentDeepest`, and the leaf outline 2 px `sagePale` |
| Heatmap (Grad-CAM) | Sequential ramp over the photo: 0 transparent → 0.4 `#ffe1d0` at 35% → 0.7 `#f6a06b` at 55% → 1.0 `#c67139` at 70% |

Overlays are rendered server-side (TDD 6.8, 6.10) with these exact values, so the app and portal show identical images.

---

## 9. Motion

| Use | Spec |
|---|---|
| Screen transitions | Platform default (expo-router stack) |
| Press feedback | Fill change only, 100 ms |
| Analysing ring | 1.1 s ease-in-out loop |
| Result reveal | Header fades in 200 ms; nothing else animates |
| Reduced motion | When the OS setting is on, the ring becomes a static icon and fades are removed |

---

## 10. Tokens file (`shared/tokens.ts`)

```ts
export const color = {
  ground: '#f5ead8', surface: '#ebddc5', surfacePressed: '#dcd3c4',
  ink: '#201e1d', inkHover: '#2e2b25', inkSecondary: '#474238', inkMuted: '#645c50', inkFaint: '#a19786',
  cameraDark: '#1d1b20', onDark: '#eee7db',
  accent: '#c67139', accentHover: '#b2622d', accentDeep: '#8c491a', accentDeepest: '#402310',
  accentInk: '#643312', accentMid: '#f6a06b', accentPale: '#ffe1d0', accentPaler: '#ffc6a5',
  sageDeep: '#272e1b', sageInk: '#3d472b', sageDark: '#56633f', sage: '#728157',
  sageLight: '#aebf92', sagePale: '#e1eecc', sagePalest: '#f0fae1',
} as const;

export const line = {
  insideCard: 'rgba(32,30,29,0.14)', tableRow: 'rgba(32,30,29,0.08)', tableHeader: 'rgba(32,30,29,0.20)',
  control: 'rgba(32,30,29,0.22)', onDark: 'rgba(245,234,216,0.20)', scrimPhoto: 'rgba(32,30,29,0.50)',
} as const;

export type Band = 'healthy' | 'mild' | 'moderate' | 'severe' | 'critical';
export const bandOrder: readonly Band[] = ['healthy', 'mild', 'moderate', 'severe', 'critical'];
export const band: Record<Band, { fill: string; ink: string }> = {
  healthy:  { fill: color.sagePale,      ink: color.sageInk },
  mild:     { fill: color.accentPale,    ink: color.accentInk },
  moderate: { fill: color.accentMid,     ink: color.accentDeepest },
  severe:   { fill: color.accentDeep,    ink: color.accentPale },
  critical: { fill: color.accentDeepest, ink: color.accentPaler },
};
export const neutral = { fill: color.surfacePressed, ink: color.inkSecondary } as const;
export const plate = { color: color.accentDeepest, width: 2 } as const;

export const space = [2, 4, 6, 8, 10, 12, 14, 16, 18, 20, 22, 24, 26, 30, 34, 46] as const;
export const radius = { pill: 999, cardLg: 28, card: 24, tile: 24, thumb: 16, strip: 10 } as const;
export const target = { button: 60, listRow: 66, settingsRow: 72, tabItem: 58, tile: 72, portalButton: 44 } as const;

export type Lang = 'en' | 'kn' | 'hi' | 'ta';
export type Weight = 400 | 600 | 700;

// Exact family names registered by useFonts in mobile/app/_layout.tsx.
// Android ignores fontWeight for custom fonts, so each weight is its own family.
const heading: Record<Lang, Record<Weight, string>> = {
  en: { 400: 'Baloo2_500Medium', 600: 'Baloo2_600SemiBold', 700: 'Baloo2_700Bold' },
  hi: { 400: 'Baloo2_500Medium', 600: 'Baloo2_600SemiBold', 700: 'Baloo2_700Bold' },
  kn: { 400: 'BalooTamma2_500Medium', 600: 'BalooTamma2_600SemiBold', 700: 'BalooTamma2_700Bold' },
  ta: { 400: 'NotoSansTamil_600SemiBold', 600: 'NotoSansTamil_600SemiBold', 700: 'NotoSansTamil_700Bold' },
};
const body: Record<Lang, Record<Weight, string>> = {
  en: { 400: 'NotoSans_400Regular', 600: 'NotoSans_600SemiBold', 700: 'NotoSans_700Bold' },
  hi: { 400: 'NotoSansDevanagari_400Regular', 600: 'NotoSansDevanagari_600SemiBold', 700: 'NotoSansDevanagari_700Bold' },
  kn: { 400: 'NotoSansKannada_400Regular', 600: 'NotoSansKannada_600SemiBold', 700: 'NotoSansKannada_700Bold' },
  ta: { 400: 'NotoSansTamil_400Regular', 600: 'NotoSansTamil_600SemiBold', 700: 'NotoSansTamil_700Bold' },
};
export const headingFamily = (lang: Lang, weight: Weight = 600) => heading[lang][weight];
export const bodyFamily = (lang: Lang, weight: Weight = 400) => body[lang][weight];
// On the web (portal), the same functions return CSS family names instead:
// 'Baloo 2', 'Baloo Tamma 2', 'Noto Sans', 'Noto Sans Kannada', 'Noto Sans Devanagari', 'Noto Sans Tamil'.
```

`bandFor(pct)` and the status sort live in `shared/severity.ts`; number and currency formatting live in `shared/format.ts` (`Intl.NumberFormat('en-IN')`).

---

## 11. Checklist for every new screen

- [ ] Uses only tokens; no raw hex in components
- [ ] One primary action
- [ ] Renders in all 4 languages without clipping (screenshot each)
- [ ] Every band or status shows a text label
- [ ] Every number has a unit and, if external, a source line
- [ ] Touch targets meet section 4.1
- [ ] Empty, loading and error states designed
