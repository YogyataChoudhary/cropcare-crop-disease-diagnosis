# Windows laptop setup

For the laptop (Windows 11, Intel i7-1360P, 16 GB, no NVIDIA GPU: the model runs on the CPU). About 45 minutes, most of it the package download. Needs admin rights once (step 4) and internet for step 3.

You type every command in **PowerShell** (Start menu → "PowerShell"). Lines starting with `.venv\...` are run from the `C:\CropCare\CropCare` folder.

## 1. Copy and unzip the bundle

- [ ] Copy `cropcare_windows_bundle.zip` (about 500 MB, from the Mac's `data/backups/`, via USB or Google Drive) to the laptop.
- [ ] Right-click → Extract All → to `C:\CropCare`. You get `C:\CropCare\CropCare\...`. Keep the path short and **outside OneDrive** (OneDrive folders break long paths and file locks).

The bundle holds the code, the frozen model 2026.10.2, the built portal, the 16 sample images, the 40 seed images and the model weights. It has no passwords and no database.

## 2. Install Python 3.11

```powershell
winget install -e --id Python.Python.3.11
```

Close and reopen PowerShell, then check: `py -3.11 --version` prints `Python 3.11.x`. (Without winget: python.org → Python 3.11 Windows installer, tick "Add python.exe to PATH".)

## 3. Create the environment and install packages (about 15 min, about 2 GB)

```powershell
cd C:\CropCare\CropCare
py -3.11 -m venv .venv
.venv\Scripts\python -m pip install --upgrade pip
.venv\Scripts\python -m pip install -r requirements.txt
```

The last command ends with `Successfully installed ...`. If it stops with a red error, send me the last 20 lines.

## 4. Allow the phone to reach the laptop (admin, once)

```powershell
.venv\Scripts\python scripts\run.py firewall
```

It prints one command. Open **PowerShell as administrator** (Start → right-click PowerShell → Run as administrator), paste that command, press Enter.

## 5. Power settings (important for speed)

The sample (about 10 minutes) runs **on battery**, so speed must be measured on battery too.
- [ ] Settings → System → Power & battery → Power mode: **Best performance** for **both "On battery" and "Plugged in"** (Windows 11 keeps a separate setting for each).
- [ ] Same page → Energy saver (battery saver): turn it **off**, and set "Turn energy saver on automatically" to **Never** (it throttles the CPU, by default from 20%).
- [ ] Same page → Screen and sleep: "On battery, put my device to sleep after" → 30 minutes or more.
- [ ] Before the sample: battery **charged to 100%**; a 10-minute sample uses about 10–15%.

## 6. Check everything

```powershell
.venv\Scripts\python scripts\run.py doctor
```

Every line should say `OK` and end with `all good`. It creates `.env` with new random passwords for `officer1`, `officer2` and the farmers (app login `ravi`); open `.env` in Notepad to read them.

## 7. Seed, test, verify the sample images

```powershell
.venv\Scripts\python scripts\run.py seed
.venv\Scripts\python scripts\run.py test
.venv\Scripts\python scripts\run.py verify-sample
```

- `seed`: ends with `'created': 40`.
- `test`: ends with `passed` and some `skipped`, no `failed` (7 tests need the training data, which is not on this laptop).
- `verify-sample`: 16 lines starting with `OK`. **A `DIFF` line means that sample image behaves differently on this laptop: send me the output** (two images are close to the 60% cut-off: `sample1_tomato_late_blight` and `e2e_uncertain`).

## 8. Start the server on the hotspot

- [ ] Turn on your phone's hotspot; connect the laptop **and the test phone** to it.
- [ ] Start the server:

```powershell
.venv\Scripts\python scripts\run.py serve
```

- [ ] If Windows asks whether Python may use the network, tick both private and public networks and click **Allow**.
- [ ] It prints addresses like `http://192.168.x.x:8000`. On the test phone's browser, open `http://<that address>:8000/health`: it must show `"model_version":"2026.10.2"`.
- [ ] On the laptop, open `http://localhost:8000/portal/` and log in as `officer1` (password from `.env`).
- [ ] In the app, Server address screen: enter the same `http://<address>:8000`.

Leave this window open while testing; Ctrl+C stops the server.

## 9. Speed and reliability on this laptop (send me the results)

In a **second** PowerShell window, from `C:\CropCare\CropCare`, with the server still running:

```powershell
.venv\Scripts\python scripts\run.py bench
.venv\Scripts\python scripts\run.py soak
```

- `bench` (about 1 min): run it **twice**, once plugged in and once **on battery** (unplugged, settings from step 5). Send me the `p50_s` and `p95_s` lines of both (target p95 ≤ 1.5 s; the battery run is the one that counts for the sample).
- `soak` (30 min, plugged in, leave the laptop alone): send me the last lines; it must say `"pass": true`.

## If something goes wrong

| Problem | Fix |
|---|---|
| Phone can't open `/health` | Step 4 done? On the laptop: Settings → Network → hotspot connection → Network profile: Private. Some phone hotspots block devices from seeing each other: then use the laptop's own Mobile hotspot (Settings → Network & internet → Mobile hotspot) and join the test phone to it |
| `bench` p95 above 1.5 s | Tell me; the plan's fallbacks are lighter background removal (u2netp), then skipping the heatmap on "not sure" results |
| `pip install` fails | Send me the last 20 lines |
| Anything else | Send me the full output of `run.py doctor` |
