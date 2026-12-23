# ------------------------------------------------------------------------------
### Record
# ------------------------------------------------------------------------------

# The work record of fgraph lives in .fgraph/; the fgraph command reads and writes
# it. Its moves take arguments a fixed target cannot carry -- run them as fgraph
# commands: fgraph add | start | commit | complete | land | verify.
FGRAPH ?= fgraph

# A checkout without .fgraph/ -- a fresh clone, CI -- warns once and passes.
HAS_FGRAPH = $(wildcard .fgraph/config.toml)
NO_FGRAPH  := no record of fgraph in this checkout -- .fgraph/config.toml is missing

.PHONY: record-status
record-status: ## Show the buckets of the record
	$(if $(HAS_FGRAPH),@$(FGRAPH) status)
	$(if $(HAS_FGRAPH),$(call log_done,record status shown),$(call log_warn,$(NO_FGRAPH)))

.PHONY: record-backlog
record-backlog: ## List the whole backlog of the record
	$(if $(HAS_FGRAPH),@$(FGRAPH) status --backlog)
	$(if $(HAS_FGRAPH),$(call log_done,record backlog listed),$(call log_warn,$(NO_FGRAPH)))

.PHONY: record-knowledge
record-knowledge: ## List the live knowledge of the record
	$(if $(HAS_FGRAPH),@$(FGRAPH) knowledge --live)
	$(if $(HAS_FGRAPH),$(call log_done,record knowledge listed),$(call log_warn,$(NO_FGRAPH)))
