# CIBRC re-verification of KB chemical lines (phase 4, step 6)

Date: 2026-10-04. Rule (TDD 8.1 rule 4): a `confirmed` line not found for that crop and target in the current CIBRC "Major Uses of Pesticides" list becomes `not_confirmed`. Chlorpyriphos and dimethoate lines are deleted if banned or restricted for the crop (TDD 8.1 rule 5).

## Lists used (all downloaded from ppqs.gov.in, Major Uses of Pesticides page, on 2026-10-04)

| Key | List | URL |
|---|---|---|
| CIB-F26 | Fungicides, up to 31.03.2026 (current) | https://ppqs.gov.in/sites/default/files/2._chemical_mup_fungicide_as_on_31.03.2026_0.pdf |
| CIB-I26 | Insecticides, up to 31.03.2026 (current) | https://ppqs.gov.in/sites/default/files/updated_mup_insecticide_as_on_31.03.2026_c.pdf |
| CIB-BI26 | Bio-insecticides, up to 31.03.2026 (current) | https://ppqs.gov.in/sites/default/files/6._mup_bio_insecticide_31.03.2026.pdf |
| CIB-F24 | Fungicides, up to 31.03.2024 (the list named in TDD 8.1; cross-check) | https://ppqs.gov.in/sites/default/files/fungicides_31.03.2024.pdf |
| Banned list | "List of pesticides which are banned, refused registration and restricted in use", updated 31.07.2026 | https://ppqs.gov.in/sites/default/files/list_of_pesticides_which_are_banned_refused_registration_and_restricted_in_use.pdf |

The site was reachable. A newer fungicide list (31.03.2026) than the one named in TDD 8.1 (31.03.2024) is published, so the 2026 lists are the reference and their date (2026-03-31) is stored in `sources.yaml`. Every fungicide line was also found in the 31.03.2024 list, so the result is the same against either list.

## Per-line result (crop, target, formulation as listed)

| Class | Line | CIBRC entry found | Result |
|---|---|---|---|
| tomato_leaf_early_blight | Mancozeb 35% SC, 1 kg/acre, PHI 10 | F26 + F24: Tomato early blight & late blight, PHI 10 | confirmed |
| tomato_leaf_early_blight | Azoxystrobin 23% SC, 200 ml/acre, PHI 3 | F26 + F24: Tomato early & late blight, 500 ml/ha, PHI 3 | confirmed |
| tomato_leaf_early_blight | Azoxystrobin 18.2% + Difenoconazole 11.4% SC, 200 ml/acre, PHI 5 | F26 + F24: Tomato early & late blight, 1 ml/L, PHI 5 | confirmed |
| tomato_leaf_late_blight | Cymoxanil 8% + Mancozeb 64% WP, 1500 g/ha, PHI 10 | F26 + F24: Tomato late blight, 1500 g/ha, PHI 10 | confirmed |
| tomato_leaf_late_blight | Cyazofamid 34.5% SC, 80 ml/acre, PHI 3 | F26 + F24: Tomato late blight, 200 ml/ha, PHI 3 to 5 | confirmed |
| tomato_leaf_late_blight | Mancozeb 35% SC, 1000 g/acre, PHI 10 | F26 + F24: Tomato early & late blight, PHI 10 | confirmed |
| tomato_leaf_septoria_leaf_spot | Fluxapyroxad 250 g/l + Pyraclostrobin 250 g/l SC, 200 to 250 ml/ha, PHI 10 | F26 + F24: Tomato early blight, Septoria leaf spot, 200 to 250 ml/ha, PHI 10 | confirmed |
| tomato_leaf_yellow_leaf_curl_virus | Imidacloprid 17.8% SL, 3 ml/10 L, PHI 3 | I26: Tomato whitefly, 150 to 175 ml/ha, PHI 3 | confirmed |
| tomato_leaf_yellow_leaf_curl_virus | Spiromesifen 22.9% SC, 1.25 ml/L, PHI 3 | I26: Tomato white flies & mites, 625 ml/ha, PHI 3 | confirmed |
| tomato_leaf_yellow_leaf_curl_virus | Thiamethoxam 25% WG, 200 g/ha, PHI 5 | I26: Tomato whitefly, 200 g/ha, PHI 5 | confirmed |
| tomato_leaf_spider_mite | Fenazaquin 10% EC, 1250 ml/ha, PHI 7 | I26: Tomato two-spotted spider mite, 1250 ml/ha, PHI 7 | confirmed |
| tomato_leaf_spider_mite | Spiromesifen 22.9% SC, 625 ml/ha, PHI 3 | I26: Tomato white flies & mites, 625 ml/ha, PHI 3 | confirmed |
| potato_leaf_early_blight | Mancozeb 75% WP, 2 g/L | F26 + F24: Potato late blight, early blight, 1.5 to 2 kg/ha | confirmed |
| potato_leaf_early_blight | Copper oxychloride 50% WP, 2.5 kg/ha | F26 + F24: Potato early blight, 2.5 kg/ha | confirmed |
| potato_leaf_late_blight | Mancozeb 75% WP, 0.2% | F26 + F24: Potato late blight | confirmed |
| potato_leaf_late_blight | Cymoxanil 8% + Mancozeb 64% WP, 1500 g/ha, PHI 10 | F26 + F24: Potato late blight, 1500 g/ha, PHI 10 | confirmed |
| potato_leaf_late_blight | Metalaxyl-M 4% + Mancozeb 64% WP, 2500 g/ha, PHI 24 | F26 + F24: Potato late blight, 2500 g/ha, PHI 24 | confirmed |
| potato_leaf_viral | Dimethoate 30% EC (aphid vector) | I26: Potato aphid, 660 ml/ha | confirmed; restriction check passed (below); **dose changed** from TNAU's 2 ml/L to the label dose 660 ml/ha in 500 to 1000 L, because 2 ml/L exceeds the label |
| potato_leaf_viral | Thiamethoxam 25% WG, 100 g/ha (aphid vector) | I26: Potato aphids, foliar 100 g/ha, PHI 77 | confirmed (PHI 77 added from the list) |
| maize_leaf_common_rust | Kresoxim-methyl 44.3% SC, 1 ml/L, PHI 25 | F26 + F24: Maize turcicum leaf blight, rust, 500 ml/ha, PHI 25 | confirmed |
| maize_leaf_common_rust | Fluxapyroxad 167 g/l + Pyraclostrobin 333 g/l SC, 300 ml/ha, PHI 41 | F26 + F24: Maize turcicum leaf blight, common rust, 300 ml/ha, PHI 41 | confirmed |
| maize_leaf_northern_leaf_blight | Mancozeb 75% WP, 2.5 g/L | F26 + F24: Maize leaf blight, downy mildew, 1.5 to 2 kg/ha | confirmed |
| maize_leaf_northern_leaf_blight | Kresoxim-methyl 44.3% SC, 1 ml/L, PHI 25 | F26 + F24: Maize turcicum leaf blight, rust, PHI 25 | confirmed |

Research-pass `not_confirmed` lines (checked; no downgrade possible):

| Class | Line | Finding | Result |
|---|---|---|---|
| tomato_leaf_spider_mite | Wettable sulphur 50% WP, 2 g/L | No sulphur product listed for tomato (F26) | not_confirmed (unchanged) |
| potato_leaf_bacterial | Stable bleaching powder 12 kg/ha | Not a registered pesticide in the lists | not_confirmed (unchanged) |
| potato_leaf_insect_pest | Chlorpyriphos 20% EC 2 L/ha | Not listed for potato (I26); restriction check passed (below) | not_confirmed (unchanged) |
| potato_tuber_dry_rot | Mancozeb seed-tuber dip | Mancozeb 75% WP potato use is foliar blight only (F26) | not_confirmed (unchanged) |
| maize_leaf_fall_armyworm | Azadirachtin 1500 ppm, 5 ml/L | Azadirachtin 0.15% EC not listed for maize (BI26) | not_confirmed (unchanged) |
| maize_leaf_fall_armyworm | Emamectin benzoate 5% SG, 0.4 g/L | Not listed for maize (I26) | not_confirmed (unchanged) |
| maize_leaf_fall_armyworm | Chlorantraniliprole 18.5% SC, 0.4 ml/L | I26: Maize fall armyworm, 200 ml/ha (= 0.4 ml/L at 500 L), PHI 10 | **upgraded to confirmed** (Appendix A.3 note: not_confirmed only because the list could not be opened) |
| maize_leaf_fall_armyworm | Spinetoram 11.7% SC, 0.5 ml/L | I26: Maize fall armyworm, 250 ml/ha (= 0.5 ml/L at 500 L), PHI 32 | **upgraded to confirmed** (same reason) |

Summary: 23 research-pass `confirmed` lines: 23 confirmed, 0 downgraded, 0 deleted. 2 `not_confirmed` lines upgraded. One dose changed to the label dose (dimethoate).

## Chlorpyriphos and dimethoate (banned/restricted list updated 31.07.2026)

- **Chlorpyriphos:** restricted, "banned for use in Ber, Citrus and Tobacco" (S.O. 4294(E), 3 Oct 2023). Not banned or restricted for potato, so the potato line is kept (`not_confirmed`, not in the potato label).
- **Dimethoate:** restricted, "banned for use in fruits and vegetables that are consumed as raw food items" (S.O. 4294(E), 3 Oct 2023). Potato is not eaten raw, and the 31.03.2026 insecticide list still registers dimethoate 30% EC for potato aphid, so the line is kept (`confirmed`). If the reviewer reads the order as covering all vegetables, delete this line; potato viral then keeps thiamethoxam only.

## Source pages

Reachability check on 2026-10-04: most TNAU pages, NHB, TNDA, Plantwise, UC IPM, Rutgers, PNW and Herald returned 200. TN-TOM (`horti_vegetables_tomato.html`) returned 404; TN-FW, TN-WF, TN-POT and IIMR timed out (the TNAU server was slow and intermittent). The keys and URLs are kept as in TDD Appendix A.

**Update 2026-10-04 (user decision):** the dimethoate line for potato aphids (potato_leaf_viral) was **deleted** and dimethoate added to the excluded-actives list. It was legal for potato, but it is a WHO class II organophosphate under a partial Indian restriction, and thiamethoxam 25% WG (confirmed) still covers the aphid vector.
