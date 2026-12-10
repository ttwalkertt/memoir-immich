# Memoir

Memoir helps an author develop a personal memoir through photographs, conversation and durable, source-linked knowledge. Immich owns the media. A local SQLite database belongs to Memoir. The LLM will plan interviews, interpret photographs, propose connections and draft narrative. Application code controls access, validates evidence and owns durable writes.

## Development quick start

Use Python 3.12 or later and uv. CI runs on Python 3.12. From the repository root:

```sh
uv sync --locked
uv run memoir db init
uv run memoir doctor
uv run pytest
```

This works offline after dependencies have been installed. The default database is `private/memoir.sqlite3`. Doctor returns success with a current database and reports an unconfigured Immich connection as skipped.

## Connect a local Immich installation

Copy `.env.example` to `.env`, restrict it with `chmod 600 .env` and edit it locally. Set the HTTPS API base including `/api`, a dedicated read-only key with `asset.read` and `asset.view`, and a stable `IMMICH_REPOSITORY_ID`. Generate this UUID once with `uv run python -c "import uuid; print(uuid.uuid4())"` and retain it across host changes. All still photographs accessible to that account are authorized for local use. No photo-ID list is needed. External inference requires separate authorization. Configure `IMMICH_CA_FILE` for a private certificate authority. The adapter checks the server version and authentication before any asset access.

```sh
uv run --env-file .env memoir db init
uv run --env-file .env memoir doctor
uv run --env-file .env memoir immich status
uv run --env-file .env memoir immich assets --limit 5
uv run --env-file .env memoir immich asset <asset-uuid>
uv run --env-file .env pytest --live -m live
```

Replace the angle-bracket argument with an accessible still photograph’s ID. Listing uses bounded metadata search and fetches no previews. The opt-in live test discovers one still photograph and retrieves its metadata and preview into memory. Local CLI asset output may contain private filenames. Use synthetic fixtures for bug reports and CI.

## Bootstrap scope

The installable CLI, packaged migration, read-only HTTP adapter, transport-independent photo tools and provider-neutral conversation contract are implemented. The API contract targets stable Immich 3.4.2. An explicit [end-to-end smoke test](docs/development.md#end-to-end-smoke-test) verifies the configured model, tool calling and analysis of one Immich preview. Its live transfer requires the `--send-one-photo` flag.

Single-photo interviews now save the transcript and proposed assertions with quoted evidence in SQLite. Resume by session ID after restarting the CLI. See the [interview procedure](docs/development.md#photograph-based-interview). Use the [local assertion review commands](docs/development.md#review-extracted-assertions) to confirm, reject or correct extracted claims. Resumed interviews use those decisions. Chapter generation, host selection and deployment remain deferred. See the [M1 workflow](docs/roadmap.md), [architecture](docs/architecture.md), [data model](docs/data-model.md), [development and verification instructions](docs/development.md) and [decision records](docs/adr/README.md).

Maintained by [Tim Walker](https://github.com/ttwalkertt).
