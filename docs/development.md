# Development

Run from the checkout root with Python 3.12+ and uv on PATH.

```sh
uv sync --locked
uv run ruff format --check .
uv run ruff check .
uv run mypy src
uv run pytest
```

The lock records exact artifacts and hashes. CI installs uv and runs the same commands on Linux. Use `uv lock --upgrade` only as part of a reviewed dependency update. Local settings are read from the process environment. Use `uv run --env-file .env` for private dotenv files. Relative database paths resolve against the working directory. Use an absolute location when invoking the CLI from several directories.

## Layout

- `src/memoir/domain` and `tools` define the normalized photo types and synchronous tool contract.
- `integrations/immich` owns HTTP and upstream DTOs. `integrations/llm` defines a provider protocol.
- `repositories` owns SQLite and packaged Alembic revisions. `cli` handles arguments, configuration and diagnostics.
- `tests/unit` uses synthetic data and HTTPX MockTransport. `tests/integration` contains the opt-in live gate.
- `scripts` holds the upstream operation-contract generator. `docs/adr` records adopted design decisions.

## Local operation

`memoir db init` migrates the configured SQLite file to head and can be repeated. New files use owner-only permissions. Keep the private directory on a local disk. Store all personal working material and exports in an ignored private directory or outside the checkout.

`memoir doctor` checks configuration, dependency versions, database revision and optional authenticated connectivity. A missing database returns 1 and suggests initialization. Invalid settings or command syntax return 2. Operational failures return 1. API errors omit response bodies and credentials. DEBUG logging does not enable HTTP tracing.

## Adapter qualification

Use the exact live commands in the README on a machine that trusts and can reach the server. CI never passes `--live`. A version mismatch stops access. For a new release inspect its tagged OpenAPI paths, permissions, schemas and response media types, update the digest, regenerate and review the narrow contract, then rerun synthetic and opt-in live tests. Read the existing architecture before expanding discovery.

To reproduce the current generated operations:

```sh
curl -fsSL https://raw.githubusercontent.com/immich-app/immich/v3.4.2/open-api/immich-openapi-specs.json -o /tmp/immich-openapi.json
uv run python scripts/generate_immich_contract.py /tmp/immich-openapi.json
git diff --exit-code -- src/memoir/integrations/immich/operations.py
```
