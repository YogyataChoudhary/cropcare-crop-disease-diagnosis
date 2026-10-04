# Phase 5 manual checklist: farmer app (doc 06, phase 5 "Test")

Date: 2026-10-05. Build: `main` at ad5800f plus the uncommitted P5 finishing changes (reviewed variants of the referral line and of the unknown result; LossCard title no longer shrinks mid-word). All `R/` result screenshots were retaken on that one bundle. Device: Android
emulator (Pixel_10 AVD, Android 16, 1080 x 2424) running Expo Go SDK 57, against the **fake pipeline** API
(`CROPCARE_FAKE_PIPELINE=1`, scratch data dir). Fixture photos are picked from the emulator gallery; the app resizes and
re-encodes them, and `fake.py` matches them by thumbnail. A few rows that the fake pipeline cannot produce (`error`,
`too_bright`, consult and none advice classes) were written directly into the scratch database.

Screenshots: `data/reports/app_screens/` (A1 to A4, A10 to A14) and `data/reports/app_screens/result/` (A5 to A9, A11 review
and refer). Result files are named `<variant>_<lang>.png` for `en`, `kn`, `hi`, `ta`; long screens are stitched from
scrolled frames, left to right. Abbreviations: `R/` = `data/reports/app_screens/result/`, `S/` = `data/reports/app_screens/`.

**Needs the test phone (P7):** live camera capture (only the gallery was used), real installed TTS voices (the emulator
used Google network voices), a real GPS fix (the emulator location was set with `geo fix`), hotspot latency (NFR-02).

## 1. FR-A acceptance criteria

| ID | Result | Evidence | Notes / P7 |
|---|---|---|---|
| FR-A01 server address + health check | Pass | `S/A1_server_en_connected.png`, `S/A1_server_en_fail.png` | |
| FR-A02 language tiles, applies at once | Pass | `S/A2_language_en.png`, `S/A2_language_kn.png`, `S/A2_language_ta.png` | |
| FR-A03 register | Pass | `S/A4_register_en_filled.png`, `S/A4_register_en_errors.png` | |
| FR-A04 stays logged in, expiry message | Pass | `S/A3_login_kn_expired.png`; kill and relaunch, section 2 | |
| FR-A05 searchable state/district, Use my location | Pass | `S/A4_register_en_state_sheet.png`, `S/A4_register_en_location.png` | GPS fix on the phone in P7 |
| FR-A06 change server in Settings | Pass | `S/A14_settings_en.png` (row), A1 reused | |
| FR-A10 create plot | Pass | `S/A12_plot_new_en.png`, `S/A12_plot_new_en_acres.png`, `S/A13_plot_en_created.png` | |
| FR-A11 plot list and detail, soil card | Pass | `S/A12_plots_en.png`, `S/A13_plot_en.png`, `S/A13_plot_en_soil_na.png` | |
| FR-A12 edit and delete plot | Pass | `S/A13_plot_en_edit.png`, `S/A13_plot_en_delete_confirm.png` | |
| FR-A20 crop tiles with photo | Pass | `R/A5_diagnose_{en,kn,hi,ta}.png` | |
| FR-A21 plant part from /taxonomy | Pass (variant) | `R/A5_diagnose_*.png` | Tuber is shown as a disabled tile "Not available right now" while `/taxonomy` reports it off, rather than hidden |
| FR-A22 plot or region, never sends state/district | Pass | `R/A5_plot_sheet_en.png`, `R/A5_plot_chosen_en.png`, `R/ok_with_plot_en.png` ("for your 1.2 ha plot"; DB row has the plot's district Kolar) | |
| FR-A23 framing guide | Pass | `R/A6_capture_leaf_{en,kn,hi,ta}.png` | |
| FR-A24 camera/gallery, 1,280 px JPEG 85 | Pass (gallery) | upload path in `mobile/src/diagnose/capture.ts` | **P7:** live camera |
| FR-A25 location attached / not attached | Pass | meta line on every result, e.g. `R/ok_severity_en.png` ("Location attached"), `R/error_en.png` ("not attached") | **P7:** real GPS fix |
| FR-A26 analysing, 30 s "taking too long" | Pass | `R/A7_analysing_*.png`, `R/A7_timeout_*.png` (server paused with SIGSTOP; Retry after resume gives the result) | |
| FR-A27 recoverable network error, photo kept | Pass | `R/A7_network_error_*.png` (airplane mode), `R/A7_retry_result_*.png` (airplane off, Retry) | |
| FR-A30 named result, measured severity | Pass | `R/ok_severity_*.png`, `R/ok_severity_mild_*.png`, `R/overlays_lesions_heatmap_en.png` | |
| FR-A31 healthy | Pass | `R/healthy_*.png` | |
| FR-A32 severity not measured | Pass | `R/ok_no_severity_disease_*.png` (maize rust), `R/ok_no_severity_pest_*.png` (bug icon) | Tuber sentence not reachable (tuber off) |
| FR-A33 uncertain | Pass | `R/uncertain_*.png` | |
| FR-A34 unknown, referred | Pass | `R/unknown_*.png`; reviewed variant `R/unknown_reviewed_*.png` ("An expert has reviewed it") | |
| FR-A35 not a plant | Pass | `R/not_plant_*.png` | |
| FR-A36 bad quality, one reason one fix | Pass | `R/bad_quality_{blurry,too_dark,too_bright,no_subject}_*.png` | |
| FR-A37 error with Retry | Pass | `R/error_*.png` | |
| FR-A38 evidence note | Pass (code) | `ResultView.tsx` shows the notice banner when `evidence === 'limited'` | No fixture class has limited evidence; not seen on screen |
| FR-A40 treatment screen | Pass | `R/advice_list_*.png` | |
| FR-A41 chemical lines, CIBRC status and date | Pass | `R/advice_list_*.png` (confirmed, "CIBRC list, 31 Mar 2026"), `R/advice_list_not_confirmed_*.png` | |
| FR-A42 no-chemical policies | Pass | `R/advice_consult_*.png`, `R/advice_none_*.png` | |
| FR-A43 source under every step, opens URL, international marker | Pass | `R/advice_none_en.png` ("(international guidance)") | Tap-to-open checked on the emulator browser only |
| FR-A44 machine-translated notice | Pass (code) | KB is native-reviewed, so no banner appears | |
| FR-A45 tuber advice | Not testable | tuber mode disabled at data freeze | |
| FR-A50 loss card | Pass | `R/ok_severity_*.png` (per hectare), `R/ok_with_plot_en.png` (plot) | |
| FR-A51 how is this calculated | Pass | expander, `R/ok_severity_en.png` | |
| FR-A52 missing inputs | Pass | `R/ok_no_loss_no_weather_*.png` ("Loss is not estimated") | "Price not available" path not reached: seed prices exist for all crops |
| FR-A55 weather card | Pass | `R/ok_severity_*.png`, `R/ok_no_severity_disease_*.png` | |
| FR-A56 weather unavailable | Pass | `R/ok_no_loss_no_weather_*.png` | |
| FR-A60 Listen speaks, tap again stops | Pass (emulator) | `R/listen_speaking_{en,kn,hi,ta}.png`; TTS dispatched to an English voice, kn-in-x-knc, hi-in-x-hie, ta-in-x-tac (audio state started); button changes to Stop and stops | **P7:** installed voices on the test phone |
| FR-A61 missing voice hides Listen | Pass (code) | `useVoice` returns null, `ListenButton` renders nothing; Settings voice row `S/A14_settings_en.png` | **P7:** check with a missing voice |
| FR-A70 history list, filters | Pass | `S/A10_history_*.png`; paging `R/A10_history_paging_en.png` (71 rows; scrolling to the end issued 4 list requests of 20, last rows reached) | |
| FR-A71 history detail + expert review | Pass | `R/history_review_confirmed_{en,kn,hi,ta}.png` ("Expert confirmed"), `R/history_review_corrected_*.png` ("Expert says: Early blight" with note) | |
| FR-A72 refer to expert | Pass | `R/A11_refer_before_after_en.png` (from history detail; DB `referred = 1`) | |
| FR-A80 settings items | Pass | `S/A14_settings_*.png` | |

## 2. Checklist items

| Item | Result | Evidence |
|---|---|---|
| Every result variant from the fake API in all 4 languages | Pass | `R/*_{en,kn,hi,ta}.png`: ok_severity, ok_severity_mild, ok_no_severity_disease, ok_no_severity_pest, ok_no_loss_no_weather, healthy, uncertain, unknown, unknown_reviewed, not_plant, bad_quality x4, error, advice x4, history_review x2, A5, A6, A7 x3 + retry |
| Kannada and Tamil wrap without clipping | Pass | all `_kn` and `_ta` files; loss and weather titles wrap between words, Hindi chips keep every word |
| Portrait lock | Pass | `R/portrait_lock_en.png` (device rotated to landscape, app stays portrait; `app.json` `orientation: portrait`) |
| Back navigation from every screen | Pass | `R/back_navigation_en.png` (capture -> Diagnose; history detail -> History; advice -> result); analysing Cancel -> capture; result -> Diagnose tab |
| Kill and relaunch keeps the login | Pass | `R/relaunch_signed_in_ta.png` (Expo Go force-stopped and relaunched: opens on Diagnose, signed in, Tamil kept) |
| Airplane mode shows the recoverable upload error | Pass | `R/A7_network_error_*.png`, `R/A7_retry_result_*.png` |
| tsc / i18n parity / hex grep | Pass | `npx tsc --noEmit` exit 0; `node scripts/i18n_parity.mjs` OK; hex grep empty |

## 3. Open for P7 on the test phone

- Live camera capture through the framing guide (FR-A24), including EXIF orientation from a real camera.
- Real GPS fix and "Location attached" with location services on the phone (FR-A25, FR-A05).
- Listen with the installed Hindi, Kannada and Tamil voices, and the hidden button when a voice is missing (FR-A60, FR-A61).
- End-to-end time over the hotspot (NFR-02) and the real pipeline instead of the fake one.
