# OpenShift development backend

Run from the repository root. Requires Linux amd64 or arm64 nodes, a default storage
class, an authenticated RHOAI MCP HTTPS endpoint and outbound access to
EnMaaS, MCP and the Kubernetes API.

## Image

Push to main or run **Container image** on main to publish
`ghcr.io/tarilabs/wfnav-lcore:latest` for linux/amd64 and linux/arm64.
Pushing a `v*` tag publishes that release without moving `latest`.
Each published build also gets a `sha-<short-commit>` tag.
Pull requests build both platforms without publishing.
The image pins a dated Lightspeed development build by digest. Release
0.7.6 lacks agent_step_persistence and uses an older inference provider schema.

After the first publish, set the **package** visibility to public in
[GitHub package settings](https://docs.github.com/en/packages/learn-github-packages/configuring-a-packages-access-control-and-visibility).
Public repository visibility alone does not enable anonymous image pulls.
Use the SHA tag in deployment.yaml to select a specific build.

## Provision

The `rhoai-wfnav` project must exist before deployment. If missing, run
`oc new-project rhoai-wfnav`.

The root Kustomization requires permission to manage cluster RBAC and
backend resources. Provision `wfnav-lcore-users` or set an existing group in
`deploy/rbac/access.yaml`.

The backend ServiceAccount uses system:auth-delegator for TokenReview and
SubjectAccessReview. Consumers need GET on the cluster-wide virtual URL
`/ls-access`. This grant can also affect other Lightspeed instances using
that path. MCP uses the caller's token for resource access.

Set `ENMAAS_API_KEY=<value>` in the gitignored root `.env` (no quotes
or export). Kustomize stores all entries in one Secret. The Deployment
injects only ENMAAS_API_KEY. Keep rendered manifests private.
Local Make targets still read exported shell variables.

Export RHOAI_MCP_BASE_URL as the trusted MCP HTTPS origin without a
trailing slash or /mcp.

```sh
oc -n rhoai-wfnav create configmap wfnav-lcore-endpoints \
  --from-literal=RHOAI_MCP_BASE_URL="${RHOAI_MCP_BASE_URL:?}" \
  --dry-run=client -o yaml | oc apply -f -
oc apply -k .
oc -n rhoai-wfnav rollout status deployment/wfnav-lcore --timeout=10m
```

## Verify

Ingress is denied by default during development. The ClusterIP uses HTTP.
Use a local tunnel with project port-forward permissions. Configure service
TLS and allow selected workloads in NetworkPolicy before direct client access.
No Route is created.

```sh
oc -n rhoai-wfnav port-forward service/wfnav-lcore 18080:8080
```

In another terminal, use a logged-in consumer identity.

```sh
oc auth can-i get /ls-access
make status PORT=18080
LCORE_AUTH_MODULE=k8s make ask PORT=18080
```

Check for successful MCP calls and projects visible to that user.
Repeat with another user and verify project and conversation isolation.
Check that a user without the access grant receives HTTP 403.
The prompt alone cannot enforce confirmation of writes.

## Updates

The root Kustomization reads the same lightspeed-stack.yaml as local runs.
The ConfigMap mount is temporary for fast iteration. Run `oc apply -k .`
after edits. Changes to the YAML or any .env value trigger pod replacement.
Retire old generated Secrets after verifying the rollout.
For image-only updates on `latest` or endpoint changes, run
`oc -n rhoai-wfnav rollout restart deployment/wfnav-lcore`.

Once stable, copy lightspeed-stack.yaml into the image at
`/etc/lightspeed-stack.yaml`, include it in the build context and workflow
paths, and remove the ConfigMap generator, volume and mount. This gives the runtime
and configuration one release version. Keep credentials and endpoints external.
Move kustomization.yaml into deploy/ once the image includes the YAML
and the deployment .env moves there too.

One replica uses SQLite on a 5 GiB PVC. Recreate rollouts interrupt service.
The PVC retains conversations across restarts.

`oc delete -k .` leaves the namespace intact. It removes cluster RBAC
and the backend, including the PVC, which can destroy stored conversations.

## GHCR retention

Every Monday at 03:17 UTC, cleanup considers wfnav-lcore images older
than 30 days. It protects `latest` and `v*` and keeps the three newest eligible
tagged and three newest eligible untagged images. Manual runs default
to dry-run. Add long-lived deployment tags to `exclude-tags` in
`.github/workflows/container-gc.yml` before they age out.
