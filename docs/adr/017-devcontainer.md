# ADR-017 — Dev container with PostgreSQL sidecar

**Status** Accepted

## Context

Contributors need a reproducible environment for `uv`, Node and the PostgreSQL
integration gate. SQLite is prohibited, and CI already uses PostgreSQL 17.4 with
disposable credentials.

## Decision

Add `.devcontainer/` using Docker Compose: a Python 3.12 workspace with the Node 22
feature and a `postgres:17.4-bookworm` sidecar that mirrors the CI database
(`tutor`/`test-only`). `post-create.sh` runs `uv sync --frozen`, `npm ci`,
`infra/ci-database.py prepare` and `app.migrate`. Docker-outside-of-Docker is
included so `docker compose` and `infra/smoke.sh` remain usable.

Alternatives: running the whole production compose stack inside the container
(heavy, requires secrets) and a single-container setup with a local PostgreSQL
(diverges from CI service topology).

## Consequences

The dev database credentials are test-only and the sidecar is not published to the
host. Keycloak, MinIO and the live smoke checks still need the root compose stack.
Validation: `devcontainer` build was not executed in this change unless recorded in
`docs/implementation-status.md`; compose syntax is checked with `docker compose config`.
