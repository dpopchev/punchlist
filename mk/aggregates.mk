.PHONY: clean
clean: $(CLEANS) ## Run every clean -- inputs, keys, settings, scratch, .venv/ untouched
	$(call log_done,cleaned: $(CLEANS) -- inputs$(comma) keys$(comma) settings$(comma) scratch$(comma) and .venv/ untouched)

# ------------------------------------------------------------------------------
### Quality
# ------------------------------------------------------------------------------

.PHONY: check
check: $(CHECKS) ## Run every check -- each layer
	$(call log_done,all checks passed)

# landing builds every deliverable through deliverables and has no recipe here:
# a layer attaches its refusals to this one target (add-python: python.mk), so a
# base-only repository lands with the deliverables built and nothing to refuse.
.PHONY: landing
landing: deliverables ## Refuse the landing while a layer gate is open -- python refuses a criterion xfail mark

.PHONY: deliverables
deliverables: $(DELIVERABLES) ## Build every deliverable -- the landing runs it
ifeq ($(strip $(DELIVERABLES)),)
	$(call log_warn,no deliverable declared -- add one with DELIVERABLES += <target>)
else
	$(call log_done,deliverables built: $(DELIVERABLES))
endif
