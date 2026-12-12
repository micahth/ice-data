.PHONY: reproduce

WORK_DIR ?= /tmp/ice-reproduction

reproduce:
	python analysis/download_data.py
	docker build --platform linux/amd64 -t ice-data-forecast analysis/forecast-container
	unset ICE_DATA_DIR; PYTHONPATH=analysis python analysis/reproduce.py --forecast-image ice-data-forecast --work-dir "$(WORK_DIR)"
