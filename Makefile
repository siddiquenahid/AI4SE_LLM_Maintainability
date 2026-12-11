# Shortcuts for the checks in README.md. Standard library only; set PYTHON to choose the interpreter.
PYTHON ?= python3

.PHONY: verify manifest tables unpack answers test

verify: manifest tables          ## Level 1: files intact, every table rebuilt and compared (~2 min)

manifest:
	$(PYTHON) tools/verify.py manifest

tables:
	$(PYTHON) tools/verify.py tables

unpack:                          ## extract data/raw/ into study/swebench_featbench/runs/ (~1.3 GB)
	$(PYTHON) tools/verify.py unpack

answers: unpack                  ## Level 2: rebuild the answer tables from the raw runs
	$(PYTHON) tools/verify.py answers

test:                            ## pipeline unit tests (need python3.12 on PATH) and pair validation
	cd study && $(PYTHON) -m unittest discover -s tests && $(PYTHON) run.py pairs validate
