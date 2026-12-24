# Targets fail loudly when a required input is absent. Nothing here downloads data.
# Windows without GNU make: run the same commands by hand (see README, "Exact commands").
PY ?= python
PYTHONPATH := src
export PYTHONPATH

.PHONY: lint test validate-sources panel train stress figures dry-run fig1

lint:
	$(PY) -m ruff check src scripts tests

test:
	$(PY) -m pytest

# Exits non-zero when a source marked required in configs/datasets.yaml is absent.
validate-sources:
	$(PY) scripts/validate_sources.py

# Inventory + potential-accessibility panels from available (non-licensed) sources only.
panel:
	$(PY) scripts/build_inventory.py
	$(PY) scripts/build_accessibility.py

train:
	$(PY) scripts/run_experiments.py --stage train

# Simulated disruption scenarios; outputs are labelled simulated and kept apart from observed tables.
stress:
	$(PY) scripts/run_experiments.py --stage stress

figures:
	$(PY) scripts/render_figures.py
	$(PY) scripts/write_results_summary.py

# Fixture-only smoke run. No downloads. Outputs go to data/dry_run/, never to empirical paths.
dry-run:
	$(PY) scripts/build_inventory.py --dry-run
	$(PY) scripts/build_accessibility.py --dry-run
	$(PY) scripts/run_experiments.py --stage train --dry-run
	$(PY) scripts/run_experiments.py --stage stress --dry-run
	$(PY) scripts/render_figures.py --dry-run

# Stage manifests (reports/pipeline) from existing result tables, then Figure 1 from those manifests.
fig1:
	PYTHONPATH=src:. $(PY) -m pipelines.ev_access_pipeline.run_all
