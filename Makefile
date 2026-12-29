# Resell Test. Python 3.11+ standard library only; `make bench` needs no network and no keys.
PYTHON ?= python3

.PHONY: bench check arweave-dry-run test capture pre state outcome

# Rebuild bench/results.json, bench/failures.jsonl and the verifier's data from saved chain evidence.
bench:
	$(PYTHON) -m resell.bench
	$(PYTHON) -m resell.site

# Fail if the committed results differ from what the evidence gives.
check:
	$(PYTHON) -m resell.bench --check

# Prepare every saved run for Arweave. Sends 0 bytes.
arweave-dry-run:
	for run in $$(ls bench/evidence); do $(PYTHON) -m resell.arweave $$run || exit 1; done

test:
	$(PYTHON) -m unittest discover -s tests

# New measurement (network, 2 to 3 hours): capture, pre, state right after C+60m, then outcome. All but capture need RUN=<run id>.
capture:
	$(PYTHON) -m resell.snapshot candidates
	$(PYTHON) -m resell.snapshot freeze

pre state outcome:
	$(PYTHON) -m resell.collect $(RUN) $@
