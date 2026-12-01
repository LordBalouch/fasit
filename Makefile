PY := .venv/bin/python

.PHONY: build show test lint fmt

# Rebuilds data/ from the generators. The tests fail if the committed files differ.
build:
	$(PY) -m fasit.build

# A summary of the test set; `make show ID=H1-03 V=D` shows one prompt.
show:
	$(PY) -m fasit.show $(ID) $(V)

test:
	.venv/bin/pytest

lint:
	.venv/bin/ruff check .
	.venv/bin/ruff format --check .

fmt:
	.venv/bin/ruff check --fix .
	.venv/bin/ruff format .
