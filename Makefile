PY := .venv/bin/python
export PYTORCH_ENABLE_MPS_FALLBACK := 1

.PHONY: setup data train eval test serve bench portal seed sample check-mps cache-weights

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
	@echo "phase 1: manifest -> preresize -> dedup -> split -> freeze (not yet implemented)"; exit 1

train:
	@echo "phase 2: not yet implemented"; exit 1

eval:
	@echo "phase 3b: not yet implemented"; exit 1

test:
	$(PY) -m pytest server/tests ml/tests
	cd mobile && npx tsc --noEmit
	cd web && npx tsc --noEmit

serve:
	cd server && ../$(PY) -m uvicorn app.main:app --host 0.0.0.0 --port 8000

bench:
	$(PY) ml/bench_serve.py

portal:
	cd web && npx vite build
	rm -rf server/static/portal/* && cp -R web/dist/* server/static/portal/

seed:
	cd server && ../$(PY) seed.py --sample $(if $(FAKE),--fake,)

sample: test portal seed serve
