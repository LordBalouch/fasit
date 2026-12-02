PY := .venv/bin/python

.PHONY: build show test lint fmt run score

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

# Asks every model every task (hours). caffeinate keeps the Mac awake while it runs: when it
# sleeps, the run stops until it wakes. Can be stopped and started again.
run:
	caffeinate -i $(PY) -m fasit.run $(MODELS)

score:
	$(PY) -m fasit.score
