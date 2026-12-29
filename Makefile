PYTHON ?= python
VENV ?= .venv
ifeq ($(OS),Windows_NT)
	VENV_PY := $(VENV)/Scripts/python.exe
	VENV_PIP := $(VENV)/Scripts/pip.exe
else
	VENV_PY := $(VENV)/bin/python
	VENV_PIP := $(VENV)/bin/pip
endif

.PHONY: venv install test demo converse-check

venv:
	$(PYTHON) -m venv $(VENV)

install: venv
	$(VENV_PIP) install -e "./backend[dev]"

test:
	$(VENV_PY) -m pytest tests -q

demo:
	$(VENV_PY) -m claimpaw investigate --invoice INV-MAPLE-WELLNESS-001 --mode offline

converse-check:
	$(VENV_PY) -m claimpaw converse-check
