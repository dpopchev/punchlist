.SUFFIXES:
.DELETE_ON_ERROR:

SHELL       := /usr/bin/env bash
.SHELLFLAGS := -eu -o pipefail -c

MAKEFLAGS += --warn-undefined-variables
MAKEFLAGS += --no-builtin-rules --no-builtin-variables
MAKEFLAGS += --output-sync=target

.DEFAULT_GOAL := help

# ------------------------------------------------------------------------------
# Modules
# ------------------------------------------------------------------------------

# The include order is fixed: make expands prerequisites when it reads a rule.
# The head declares CHECKS, CLEANS and DELIVERABLES, a layer appends to them,
# the tail sums them up.
MK_HEAD   := mk/logging.mk mk/help.mk mk/environment.mk
MK_TAIL   := mk/aggregates.mk mk/record.mk
MK_LAYERS := $(filter-out $(MK_HEAD) $(MK_TAIL),$(wildcard mk/*.mk))
include $(MK_HEAD) $(MK_LAYERS) $(MK_TAIL)
