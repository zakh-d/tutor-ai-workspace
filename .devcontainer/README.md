# Dev container

Opens a Python 3.12 + Node 22 workspace with a PostgreSQL 17.4 sidecar (`postgres`, test-only credentials mirroring CI). `DATABASE_URL` and `PYTHONPATH=backend` are preset; `post-create.sh` runs `uv sync --frozen`, `npm ci --prefix frontend`, and applies migrations.

- Backend tests: `uv run pytest`
- Frontend: `npm test --prefix frontend`, `npm run dev --prefix frontend` (port 5173)
- Full stack (Keycloak, MinIO, Caddy): `docker compose` via the Docker-outside-of-Docker feature; see `infra/README.md`. Bind mounts then resolve on the host, so run it from a host-visible checkout.

The credentials are for this disposable database only. Never reuse them elsewhere.
