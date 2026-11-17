.PHONY: test lint demo preflight reproduce
test:
	python -m pytest -q
lint:
	ruff check src tests scripts
demo:
	python scripts/offline_demo.py --output reports/synthetic_demo.json
preflight:
	python scripts/preflight.py
reproduce:
	bash scripts/reproduce_local.sh
