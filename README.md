# RHOAI agent

[OpenShift deployment](deploy/README.md) · [Local development](#run)

Lightspeed Core Stack with RHOAI MCP and EnMaaS GLM. Configuration follows
`../lightspeed-stack/demo/lightspeed-stack-demo.yaml`.

- Model: `rits/zai-org/glm-5-3`, from `~/git/rhoai-mcp/evals/agent/models.py`.
- Model API: `https://api.enmaas.devshift.net/v1`.
- MCP endpoint at `${RHOAI_MCP_BASE_URL}/mcp`.
- Local API: `http://127.0.0.1:8080`.

## Run

Native and Podman runs serve HTTP on loopback. Only the OpenShift
deployment enables service TLS. Local runs need no OpenShift service CA.

Requires Make, Python 3, and `oc` logged into the target cluster.
Export `ENMAAS_API_KEY` in the calling shell. No key file is required.
Set `RHOAI_MCP_BASE_URL` to the current route origin for native and Podman runs.
Use the scheme and hostname with no trailing slash. Restart the stack when the route changes.

```sh
export RHOAI_MCP_BASE_URL="https://${MCP_ROUTE_HOST}"
```

### Native macOS with uv

Install `uv` and use the checkout at `~/git/lightspeed-stack`
or set `STACK_DIR`. Run in the foreground. Stop with Ctrl-C.

```sh
make native PORT=18080
```

In another terminal run

```sh
make status PORT=18080
make ask PORT=18080
```

Omit `PORT` on all commands to use 8080 when free. Native mode reads
`lightspeed-stack.yaml` directly and binds to loopback. It uses the
checkout's frozen lockfile, Python 3.12 and the `ogxlibdev` group.
Dependencies live in this repo's `.venv/`. State persists in `.local/`.
Native networking uses macOS DNS without an IP override.

### Podman

```sh
podman machine start  # macOS, if stopped
make start
make logs
```

In another terminal:

```sh
make status
make ask
make ask QUESTION='List the workbenches in my data science projects'
make stop
```

`scripts/ask.py` forwards a fresh `oc whoami -t` token through `MCP-HEADERS`.
Set `RHOAI_MCP_TOKEN` to supply a token explicitly. Tokens are kept in memory.
The EnMaaS key is passed to the container by environment variable name.
The helper sends `X-LCS-Merge-Server-Tools: true` to enable configured MCP
servers on the native Responses endpoint. Without it, this image runs the
model without those tools. HTTP 200 responses containing failed tool calls
or incomplete responses cause the helper to exit with an error.

The API has authentication disabled and is published on loopback only.
Runtime state resides in the container and is removed by `make stop`.
The system prompt requests confirmation before cluster changes.

Podman pulls `dev-latest` on each start. Override `IMAGE` to select another
tag or pin a digest. Set `PORT` to change the
host port; use the same value for `start`, `status`, and `ask`.
After editing configuration, run `make stop` and `make start`.

MCP connection failures: verify `oc whoami --show-server`, the route's
reachability, and token validity. `make status` checks service readiness;
`make ask` exercises model inference and MCP tools.
