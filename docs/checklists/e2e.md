# Phase 7: end-to-end check on the test phone

Doc 06 phase 7. Part A is set up by the builder. **Parts B to E are done by someone who did not build the app**, on the test phone, over the hotspot, with no help. Write results in the boxes; note anything odd, even if it passes.

Date: ________  Tester: ________  Laptop: ________  Phone: ________  Network: hotspot of ________

## A. Setup (builder, before the tester arrives, about 20 min)

- [ ] Laptop and test phone on the same hotspot. Laptop IP: ________
- [ ] Server running on the real models: `.venv\Scripts\python scripts\run.py serve` on the Windows laptop (`docs/checklists/windows_setup.md`; on the Mac `make serve`). The phone's browser opens `http://<laptop IP>:8000/health` and shows `"model_version":"2026.10.2"`.
- [ ] Sample data seeded: `run.py seed` (40 rows). `http://localhost:8000/portal/` opens on the laptop (the bundle ships the built portal).
- [ ] Sample images re-checked on this laptop: `run.py verify-sample` prints only `OK` lines.
- [ ] The 16 images in `data/sample/` copied to the phone gallery in a folder "CropCare test" (USB file transfer, or `adb push data/sample /sdcard/Pictures/CropCareTest` and reopen the gallery).
- [ ] App installed on the phone (release APK, or Expo Go as the fallback), server address set to `http://<laptop IP>:8000`.
- [ ] Officer login for the portal ready (officer1, password from `.env`, typed by the builder).
- [ ] A stopwatch (phone clock app on a second phone) for part D.

## B. E2E script (tester alone)

Expected results come from `sample/manifest.json`. "Gallery" means pick the named image from "CropCare test".

| # | Do this | Expected | Pass? | Notes |
|---|---|---|---|---|
| 1 | Open the app, choose English, register a new farmer (your own username), pick a state and district | Lands on the Diagnose tab | | |
| 2 | Log out, log in again | Back on Diagnose | | |
| 3 | Plots tab: create a tomato plot, 0.5 ha | Plot listed; soil shown or "not available" | | |
| 4 | Diagnose tomato leaf, choose the plot, gallery `e2e_tomato_healthy` | Healthy | | |
| 5 | Tomato, `e2e_tomato_diseased1` | Septoria leaf spot, severity shown | | |
| 6 | Tomato, `e2e_tomato_diseased2` | Verticillium wilt | | |
| 7 | Potato, `e2e_potato_healthy` / `e2e_potato_diseased1` / `e2e_potato_diseased2` | Healthy / Early blight / Late blight | | |
| 8 | Maize, `e2e_maize_healthy` / `e2e_maize_diseased1` / `e2e_maize_diseased2` | Healthy / Fall armyworm / Grasshopper, "severity not measured" | | |
| 9 | Tomato, `e2e_plantdoc` (field photo) | Late blight | | |
| 10 | Tomato, `e2e_tomato_village` (field photo) | Verticillium wilt (the true label is early blight: a known field error; the flow is what is tested) | | |
| 11 | Tomato, `e2e_blurry` | "Photo is blurry", retake tips | | |
| 12 | Tomato, `e2e_dark` | "Photo is too dark" | | |
| 13 | Tomato, **live photo of the laptop keyboard** | "Not a plant" | | |
| 14 | Tomato, `sample4_taiwan_unknown` | "We don't know this one", referred automatically | | |
| 15 | Tomato, `e2e_uncertain`, then tap **Refer to expert** | "Not sure", top-3 shown; button turns to "Referred" | | |
| 16 | Portal (laptop): log in as the officer, Review queue, open item from step 15, **Correct** it to Septoria leaf spot with a note | Saved, queue moves on | | |
| 17 | App: History tab, open the step 15 result | Shows "Expert says: Septoria leaf spot" and the note | | |
| 18 | Portal: Review queue, **Export CSV** | A CSV file downloads and opens | | |
| 19 | App: Settings, switch to **ಕನ್ನಡ**; diagnose tomato with `sample1_tomato_late_blight`; tap **Listen** | Result in Kannada, Listen speaks Kannada | | |
| 20 | App: Settings, switch back to English | Whole app in English | | |

E2E passes when every row passes with no help from the builder. ☐ Pass ☐ Fail

## C. Consistency check (10 diagnoses)

1. Tester: in the app History, open the 10 newest results and write down for each: condition, % sure, severity % and band, and loss (kg and ₹) if shown.
2. Builder: `run.py consistency --farmer <tester's username>` (asks for that farmer's password; the tester types it).
3. Compare each line the script prints with the tester's notes and with the portal detail page.

Result: ___ of 10 identical (target 10 of 10) ☐ Pass ☐ Fail

## D. Speed on the phone (NFR-02: median ≤ 4 s)

20 diagnoses with a mix of the gallery images. Start the stopwatch when you tap the button that confirms the photo; stop when the result screen appears.

| Run | Image | Seconds | Run | Image | Seconds |
|---|---|---|---|---|---|
| 1 | | | 11 | | |
| 2 | | | 12 | | |
| 3 | | | 13 | | |
| 4 | | | 14 | | |
| 5 | | | 15 | | |
| 6 | | | 16 | | |
| 7 | | | 17 | | |
| 8 | | | 18 | | |
| 9 | | | 19 | | |
| 10 | | | 20 | | |

Median: ____ s (target ≤ 4 s) ☐ Pass ☐ Fail. If it fails: doc 06 phase 7 fallback (upload at 1,024 px).

## E. Failure drills

| Drill | How | Expected | Pass? |
|---|---|---|---|
| No internet on the laptop | Turn the laptop's internet off (keep the hotspot link), diagnose a diseased leaf | Result still comes; weather says "not available"; price falls back with its date shown; no error | |
| Server stops mid-upload | Builder stops the server (Ctrl+C) right after the tester taps confirm | App shows "Could not reach the server" with Retry; after restarting the server, Retry gives the result | |
| Server restart keeps the login | Restart the server, reopen the app | Still logged in, history intact | |

## F. Builder, after the session

- [ ] 30-minute soak (NFR-07): `run.py soak` against the running server: `"pass": true`, peak memory under 8 GB.
- [ ] Record results and anything fixed in `docs/decisions.md`; commit `sample/manifest.json` if the images changed.
