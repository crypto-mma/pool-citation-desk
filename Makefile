# Resell Test. Python 3.11+ standard library only; `make bench` needs no network and no keys.
PYTHON ?= python3

.PHONY: bench check arweave-dry-run nosana-jobs nosana-dry-run test capture pre state outcome

# Candidate lists of a new capture: broad (first two runs) or fresh (trending and new pools only).
LISTS ?= broad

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

# Rewrite nosana/jobs from the pins and the saved runs.
nosana-jobs:
	$(PYTHON) -m resell.nosana build

# Check the GPU jobs end to end with stand-in answers. 0 network calls, 0 USD.
nosana-dry-run:
	$(PYTHON) -m resell.nosana dry-run

test:
	$(PYTHON) -m unittest discover -s tests

# New measurement (network, 2 to 3 hours): capture, pre, state right after C+60m, then outcome. All but capture need RUN=<run id>.
capture:
	$(PYTHON) -m resell.snapshot candidates $(LISTS)
	$(PYTHON) -m resell.snapshot freeze

pre state outcome:
	$(PYTHON) -m resell.collect $(RUN) $@
