# mk/wheel.mk -- the PACKAGE level of the Python layer (rules/python.md ->
# Levels): the wheel. Added by add-python next to mk/python.mk only when the
# project ships src/<pkg>; a helper-level repository has no dist target.
# Named to sort after python.mk: make includes mk/*.mk in sorted order.

# ------------------------------------------------------------------------------
### Package
# ------------------------------------------------------------------------------

PKG   ?= punchlist
SRC   := src/$(PKG)
TESTS := tests
DIST  := $(BUILD)/dist

$(DIST):
	@mkdir -p $@
	$(call log_warn,created $@/ -- a build artifact$(comma) removed by make clean)

# The deliverable: the built wheel (makefile.md, Deliverables -- built, not opened).
DELIVERABLES += wheel

.PHONY: wheel
wheel: | $(DIST) ## Build the wheel into build/dist/
	@rm -rf $(DIST)/*.whl
	@$(UV) build --wheel --out-dir $(DIST) >/dev/null
	$(call log_done,wheel built: $$(ls $(DIST)/*.whl))

.PHONY: dist
dist: check | $(DIST) ## Build the wheel and sdist into build/dist/
	@rm -rf $(DIST)/*
	@$(UV) build --out-dir $(DIST)
	$(call log_done,built $$(ls $(DIST)/*.whl))

# The release is the command of the developer: release checks, builds and prints, and tags
# nothing. The version of the wheel is the one `fgraph release` plans (its first line reads
# `next v0.3.0 (...)`), told to hatch-vcs through the variable setuptools_scm reads, since the
# tag does not exist yet; the wheel of a commit with that tag, built later, has the same version.
RELEASE_TAG ?= $(FGRAPH) release --yes --approved

.PHONY: release
release: check | $(DIST) ## Check, build the wheel and print the plan of the release
	@plan=$$($(FGRAPH) release) || { \
	  $(call _log_line,$(RED),FAIL,fgraph release gave no plan -- see its refusal above) exit 1; \
	}; \
	version=$$(printf '%s\n' "$$plan" | sed -nE 's/^next v([0-9][^ ]*) .*/\1/p' | head -n 1); \
	if [ -z "$$version" ]; then \
	  $(call _log_line,$(RED),FAIL,the plan of fgraph release names no next version) exit 1; \
	fi; \
	rm -rf $(DIST)/*.whl; \
	env SETUPTOOLS_SCM_PRETEND_VERSION="$$version" \
	  $(UV) build --wheel --out-dir $(DIST) >/dev/null; \
	printf '%s\n' "$$plan"; \
	$(call _log_line,$(CYAN),INFO,nothing is tagged or pushed -- to tag v$$version type) \
	printf '  %s\n' "$(RELEASE_TAG)"
	$(call log_done,wheel built: $$(ls $(DIST)/*.whl))
