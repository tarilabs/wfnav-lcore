SHELL := /bin/bash
IMAGE ?= quay.io/lightspeed-core/lightspeed-stack:dev-latest
CONTAINER ?= wfnav-lcore
PORT ?= 8080
STACK_DIR ?= $(HOME)/git/lightspeed-stack
export UV_PROJECT_ENVIRONMENT := $(CURDIR)/.venv
MCP_ROUTE_IP ?=
QUESTION ?= Which data science projects are available on my cluster?
export QUESTION MCP_ROUTE_IP RHOAI_MCP_BASE_URL

.DEFAULT_GOAL := help
.PHONY: help deploy start stop logs status ask cluster-ask native check-config

help:
	@printf '%s\n' 'make deploy | native | start | stop | logs | status | ask | cluster-ask [QUESTION="..."]'

deploy:
	@set -eo pipefail; \
		host=$$(oc -n rhoai-mcp get route rhoai-mcp \
			-o go-template='{{if and .spec.tls.termination .spec.host}}{{.spec.host}}{{end}}'); \
		: "$${host:?The rhoai-mcp Route needs a TLS host}"; \
		url="https://$$host"; \
		previous=$$(oc -n rhoai-wfnav get configmap wfnav-lcore-endpoints \
			--ignore-not-found -o jsonpath='{.data.RHOAI_MCP_BASE_URL}'); \
		oc -n rhoai-wfnav create configmap wfnav-lcore-endpoints \
			--from-literal=RHOAI_MCP_BASE_URL="$$url" --dry-run=client -o yaml | \
			oc -n rhoai-wfnav apply -f -; \
		oc apply -k .; \
		if [[ -n "$$previous" && "$$previous" != "$$url" ]]; then \
			oc -n rhoai-wfnav rollout restart deployment/wfnav-lcore; \
		fi
	oc -n rhoai-wfnav rollout status deployment/wfnav-lcore --timeout=10m

check-config:
	@test -n "$${ENMAAS_API_KEY}" || { echo 'Export ENMAAS_API_KEY first.' >&2; exit 1; }
	@test -n "$${RHOAI_MCP_BASE_URL}" || { echo 'Export RHOAI_MCP_BASE_URL first.' >&2; exit 1; }

native: check-config
	@mkdir -p -m 700 .local
	LCORE_BIND_HOST=127.0.0.1 LCORE_BIND_PORT="$(PORT)" OTEL_SDK_DISABLED=true \
		SQL_STORE_PATH="$(CURDIR)/.local/sql.db" KV_STORE_PATH="$(CURDIR)/.local/kv.db" \
		WFNAV_AGENT_STEPS_DB="$(CURDIR)/.local/agent-steps.db" \
		WFNAV_FILES="$(CURDIR)/.local/files" \
		uv run --project "$(STACK_DIR)" --frozen --no-dev --group ogxlibdev --python 3.12 \
		python "$(STACK_DIR)/src/lightspeed_stack.py" -c "$(CURDIR)/lightspeed-stack.yaml" \
		--synthesized-config-output "$(CURDIR)/.local/run.yaml"

start: check-config
	@route_host="$${RHOAI_MCP_BASE_URL#*://}"; \
		route_args=(); \
		if [[ -n "$$MCP_ROUTE_IP" ]]; then \
			route_args=(--add-host "$$route_host:$$MCP_ROUTE_IP"); \
		fi; \
		podman run --pull=always -d --name "$(CONTAINER)" \
		-p "127.0.0.1:$(PORT):8080" \
		--env LCORE_BIND_HOST=0.0.0.0 \
		"$${route_args[@]}" \
		--env ENMAAS_API_KEY --env RHOAI_MCP_BASE_URL --env OTEL_SDK_DISABLED=true \
		--env XDG_CACHE_HOME=/tmp/.cache \
		-v "$(CURDIR)/lightspeed-stack.yaml:/etc/lightspeed-stack.yaml:ro,Z" \
		"$(IMAGE)" -c /etc/lightspeed-stack.yaml \
		--synthesized-config-output /tmp/lightspeed-generated/run.yaml

stop:
	podman rm -f "$(CONTAINER)"

logs:
	podman logs -f "$(CONTAINER)"

status:
	curl --fail-with-body --silent --show-error "http://127.0.0.1:$(PORT)/readiness"

ask:
	@LCORE_URL="http://127.0.0.1:$(PORT)" python3 scripts/ask.py

cluster-ask:
	@python3 scripts/ask.py --cluster
