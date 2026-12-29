# Pin a dev build because 0.7.6 lacks agent_step_persistence and uses an older inference schema.
FROM quay.io/lightspeed-core/lightspeed-stack:dev-20261229-5452d3c@sha256:1494937ebda7d1d52068cfb7bd013bf08aa59d571774d8cea1ffbe9082f9693e
LABEL org.opencontainers.image.source="https://github.com/tarilabs/wfnav-lcore"

# Once stable, include the YAML in the build context and replace the temporary ConfigMap mount.
# COPY lightspeed-stack.yaml /etc/lightspeed-stack.yaml
