# mk/python.mk -- the Python layer, included by the base Makefile once the
# project becomes Python (add-python), at the helper and the package level.
# Uses the base's UV, LOCAL, BUILD, log_done / log_warn; appends its checks to
# CHECKS. The package level adds mk/wheel.mk (the wheel).

# ------------------------------------------------------------------------------
### Python
# ------------------------------------------------------------------------------

PYVER := .python-version
# `=` (not `:=`): read at recipe time, so the $(PYVER) rule can create the file first.
PYTHON_VERSION = $(shell cat $(PYVER) 2>/dev/null)
DEFAULT_PYTHON ?= 3.13

# --locked: every `uv run` of a target refuses a stale uv.lock, never rewrites it.
RUN := $(UV) run --locked

# Tool residuals never pollute the tree. Tools with a pyproject key are pointed at
# $(LOCAL) there (pytest, ruff); tools that only read the environment are pointed
# here. Add a line for every tool you add that writes a cache.
export PYTHONPYCACHEPREFIX          := $(abspath $(LOCAL))/pycache
export HYPOTHESIS_STORAGE_DIRECTORY := $(abspath $(LOCAL))/.hypothesis
export MYPY_CACHE_DIR               := $(abspath $(LOCAL))/.mypy_cache

# Colocated level: a module run by path imports shared code as `shared.<m>`,
# so the repository root goes on PYTHONPATH once shared/ exists.
ifneq ($(wildcard shared/.),)
export PYTHONPATH := $(CURDIR)
endif

# lock-check goes ahead of the checks of every earlier layer, so a stale uv.lock
# fails with its FAIL line, not with the refusal of $(RUN).
CHECKS := lock-check $(CHECKS)
CHECKS += lint typecheck test
CLEANS += clean-python

$(PYVER):
	@$(UV) python pin $(DEFAULT_PYTHON)
	$(call log_warn,$(PYVER) was missing -- pinned python $(DEFAULT_PYTHON); edit it and re-run make sync)

# LOCKED=1 syncs from the committed uv.lock: uv fails on a stale lock, writes nothing.
LOCKED ?=
.PHONY: sync
sync: $(PYVER) pyproject.toml | $(LOCAL) ## Create or refresh .venv and uv.lock (LOCKED=1 fails on a stale lock)
	@$(UV) sync $(if $(LOCKED),--locked)
	$(call log_done,environment synced -- python $(PYTHON_VERSION)$(comma) uv.lock current)

# uv's own message stays visible above the FAIL line, to show why the lock is stale.
.PHONY: lock-check
lock-check: ## Fail when uv.lock is stale against pyproject.toml
	@$(UV) lock --check || { \
	  $(call _log_line,$(RED),FAIL,uv.lock is stale or missing -- run make sync and commit uv.lock) exit 1; \
	}
	$(call log_done,uv.lock current)

.PHONY: lint
lint: ## Ruff check without fixes
	@$(RUN) ruff check .
	$(call log_done,ruff check clean)

.PHONY: format
format: ## Ruff format and import ordering
	@$(RUN) ruff format .
	@$(RUN) ruff check --fix --select I .
	$(call log_done,formatted)

.PHONY: typecheck
typecheck: ## Pyright over the configured paths
	@$(RUN) pyright
	$(call log_done,pyright clean)

# pytest exits 5 when it collects nothing -- a fresh layer before its first test:
# warned through _log_line (the base Makefile's one log format), never failed; with
# K set the same exit means the selector matched nothing: a [FAIL] through
# _log_line, exit 5. Every other
# non-zero exit breaks.
define _pytest
	@rc=0; $(RUN) pytest $(1) || rc=$$?; \
	if [ $$rc -eq 5 ] && [ -n "$(K)" ]; then \
	  $(call _log_line,$(RED),FAIL,no test matched K=$(K)) exit 5; \
	elif [ $$rc -eq 5 ]; then \
	  $(call _log_line,$(YELLOW),WARN,pytest collected no tests -- write the first test_<name>.py beside its module) \
	elif [ $$rc -ne 0 ]; then exit $$rc; fi
endef

# M=<category> selects one category marker (rules/python.md, Tests); unset, every category
# but integration runs -- integration runs only by name or through test-integration.
# K=<expression> is pytest's -k, the selector the check of a Task of fgraph names.
M ?=
K ?=
# TEST_WORKERS is the number of pytest-xdist workers of make test: auto is one per core, 1 runs
# the tests in turn (TEST_WORKERS=1 with -x or -s to read a failure in order). --dist loadscope
# keeps the tests of one class on one worker, so a fixture the class shares runs once for it.
TEST_WORKERS ?= auto
.PHONY: test
test: ## Pytest with doctests, in parallel (M=<marker> one category, K=<expression> matching tests, TEST_WORKERS=<workers>)
	$(call _pytest,-n $(TEST_WORKERS) --dist loadscope -m "$(if $(M),$(M),not integration)" $(if $(K),-k "$(K)"))
	$(call log_done,tests passed)

.PHONY: test-quick
test-quick: ## Pytest stopping at the first failure (M= and K= as for test)
	$(call _pytest,-x -q -m "$(if $(M),$(M),not integration)" $(if $(K),-k "$(K)"))
	$(call log_done,quick tests passed)

.PHONY: test-integration
test-integration: ## Pytest of the integration tests against the real systems
	$(call _pytest,-m integration)
	$(call log_done,integration tests passed)

# LANDING_TESTS holds the functional tests of a criterion. A strict xfail mark still on
# there refuses the landing: the Task that makes the criterion hold removes it.
LANDING_TESTS ?= tests/functional

# The landing target and its help line are the base aggregates.mk's; this is its recipe.
.PHONY: landing
landing:
	@if [ -d $(LANDING_TESTS) ] && grep -rq 'pytest.mark.xfail' $(LANDING_TESTS); then \
	  $(call _log_line,$(RED),FAIL,criterion xfail mark still on) exit 1; \
	fi
	$(call log_done,landing gate passed -- no criterion xfail mark on)

.PHONY: test-stats
test-stats: ## Show the recorded test durations
	@$(RUN) pytest --suite-stats
	$(call log_done,suite stats from the stats_file in pyproject.toml)

.PHONY: clean-python
clean-python: ## Remove the python tool caches in local/
	@rm -rf $(LOCAL)/pycache $(LOCAL)/.pytest_cache $(LOCAL)/.ruff_cache $(LOCAL)/.mypy_cache $(LOCAL)/.hypothesis
	$(call log_done,removed the python tool caches in $(LOCAL)/)
