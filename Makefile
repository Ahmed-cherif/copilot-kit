.PHONY: help test demo scaffold license-check

help:
	@echo "make test      run the 84-test suite (fast, no network)"
	@echo "make demo      run the end-to-end travel demo"
	@echo "make scaffold  create a new domain under /tmp/scaffold"
	@echo "make license-check  list files without a licence header (informational)"

test:
	cd examples/travelops-min && python -m pytest -q

demo:
	cd examples/travelops-min && python -m demo.run "from Tunis to Paris 10-12 Feb 2027 for the STEG meeting, CC-4410, max 2500 TND"

scaffold:
	python skills/governed-multi-agent-enterprise/scripts/new_domain.py --root /tmp/scaffold claims "Insurance claim"
	cd /tmp/scaffold && python -m pytest -q tests

license-check:
	@grep -rL "SPDX-License-Identifier\|Copyright" --include="*.py" examples skills | head
