# Minimal wrapper around Python module invocation so the active virtual
# environment is always used.

PYTHON ?= python
SPHINXBUILD ?= $(PYTHON) -m sphinx
SOURCEDIR = .
BUILDDIR = _build

.PHONY: help html clean

help:
	@echo "Usage: make <target>"
	@echo ""
	@echo "Common targets:"
	@echo "  html      build standalone HTML files"
	@echo "  clean     remove the build directory"

html:
	$(SPHINXBUILD) -M html $(SOURCEDIR) $(BUILDDIR)

clean:
	$(SPHINXBUILD) -M clean $(SOURCEDIR) $(BUILDDIR)
