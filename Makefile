PY := .venv/bin/python
export PYTORCH_ENABLE_MPS_FALLBACK := 1

.PHONY: setup data train eval test serve tunnel mobile-env bench soak portal seed sample check-mps cache-weights

setup:
	uv venv -p python3.11 .venv
	uv pip install -p $(PY) -r requirements.txt
	cd mobile && npm install
	cd web && npm install

check-mps:
	$(PY) ml/check_mps.py

cache-weights:
	$(PY) ml/cache_weights.py

data:
	$(PY) ml/manifest.py
	$(PY) ml/preresize.py
	cd ml && ../$(PY) dedup.py
	cd ml && ../$(PY) split.py
	cd ml && ../$(PY) contact_sheets.py

train:
	cd ml && ../$(PY) embed.py
	cd ml && ../$(PY) train_heads.py --wide-grid --no-comp
	cd ml && ../$(PY) calibrate.py
	cd ml && ../$(PY) loso.py
	cd ml && ../$(PY) plant_gate.py
	cd ml && ../$(PY) ood.py
	cd ml && ../$(PY) lesion.py
	cd ml && ../$(PY) thresholds.py
	cd ml && ../$(PY) fg_gate.py
	cd ml && ../$(PY) thresholds.py
	cd ml && ../$(PY) version.py

# probe.py first so eval_report.json includes its result (evaluate.py can exit 1 on the gate).
# ablations.py is a one-off (phase 3b): `cd ml && ../.venv/bin/python ablations.py --stage embed && ../.venv/bin/python ablations.py`
eval:
	cd ml && ../$(PY) probe.py
	cd ml && ../$(PY) evaluate.py

test:
	$(PY) -m pytest server/tests ml/tests
	cd mobile && npx tsc --noEmit
	cd web && npx tsc -b
	node scripts/i18n_parity.mjs

serve:
	scripts/serve.sh

# Fallback when neither shared Wi-Fi nor the hotspot reaches the laptop: prints an https URL for the app.
tunnel:
	cloudflared tunnel --url http://localhost:8000

mobile-env:
	scripts/mobile_env.sh

# Against a running `make serve` (real models): 50 timed POST /diagnoses -> data/reports/latency.json (E13).
bench:
	$(PY) ml/bench_serve.py

# Phase 7 soak (NFR-07): 200 diagnoses over 30 minutes against a running server -> data/reports/soak.json.
soak:
	$(PY) ml/soak.py

# Officer portal (phase 6): type-check + build, then FastAPI serves it at /portal with index.html deep links.
# Check against a running server with seeded data: node scripts/portal_check.mjs [http://localhost:8000]
portal:
	cd web && npm run build
	rm -rf server/static/portal/* && cp -R web/dist/* server/static/portal/

# Officers + sample_farmer, 2 plots, 40 seeded diagnoses (FR-S06). FAKE=1: fake pipeline, no models needed.
seed:
	cd server && ../$(PY) seed.py --sample $(if $(FAKE),--fake,)

sample: test portal seed serve
