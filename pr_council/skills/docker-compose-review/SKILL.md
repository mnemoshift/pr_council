---
name: docker-compose-review
description: Security and reliability checklist for Dockerfile and docker-compose YAML changes. Load when Dockerfile or compose files are modified.
---

# Docker & Compose Checklist

Check modified Docker / Compose files specifically for:
1. **Unpinned images**: usage of `:latest` instead of pinned version tags.
2. **Privileges**: containers running as `root` unnecessarily or using `privileged: true`.
3. **Exposed ports**: binding internal services to `0.0.0.0` instead of `127.0.0.1` or internal Docker networks.
4. **Secrets in plaintext**: credentials hardcoded directly in `environment:` instead of `.env` / secrets.
5. **Resilience**: missing `restart` policy, `healthcheck`, or memory/CPU limits where appropriate.