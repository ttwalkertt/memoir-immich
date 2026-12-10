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

Connection errors distinguish DNS lookup, certificate verification, other TLS handshake failures, refused connections, unavailable network routes and timeouts when the transport supplies a typed cause. Unclassified failures remain a general network error. Diagnostics omit raw exception text, configured URLs and credentials. A DNS failure occurs before certificate trust or authentication can be tested.

## Adapter qualification

The explicitly enabled live test discovers one account-accessible still and checks metadata and preview retrieval without displaying the photograph. An empty search fails qualification with an explanatory message. Use the live commands in the README on a machine that trusts and can reach the server. CI never passes `--live`. A version mismatch stops access. For a new release inspect its tagged OpenAPI paths, permissions, schemas and response media types, update the digest, regenerate and review the narrow contract, then rerun synthetic and opt-in live tests. Read the existing architecture before expanding discovery.

To reproduce the current generated operations:

```sh
curl -fsSL https://raw.githubusercontent.com/immich-app/immich/v3.4.2/open-api/immich-openapi-specs.json -o /tmp/immich-openapi.json
uv run python scripts/generate_immich_contract.py /tmp/immich-openapi.json
git diff --exit-code -- src/memoir/integrations/immich/operations.py
```

## End-to-end smoke test

Run this explicitly when you authorize sending the **first discovered still photograph’s preview** to the configured provider. Each invocation can select a different photograph and incurs API usage. The default pytest suite and CI use synthetic inputs.

```sh
uv sync --locked
uv run --locked --env-file .env memoir smoke --send-one-photo
```

Use the Immich settings in the README and set `MEMOIR_LLM_PROVIDER=openai`, `MEMOIR_LLM_MODEL` to a model supporting image input, function calls and structured output, and `MEMOIR_LLM_API_KEY` to the project key. Keep these settings in the ignored private environment file.

The first provider request checks two randomly chosen colors against a generated PNG. The next two check the name and arguments of a local tool call and whether the model can return its fresh value. Memoir then authenticates to Immich, discovers one still, verifies metadata identity and retrieves the preview. The fourth provider request submits the preview with a request for one visible feature. The test requires a nonempty structured observation. Its factual accuracy on the personal photograph has no independent ground truth.

Only image bytes and the analysis prompt are needed for the photo request. Memoir keeps the filename, installation and asset IDs, credentials and model observation out of the report. The OpenAI adapter requests `store=false`; provider-side retention follows the account’s applicable policies.

A successful run exits 0. A failure reports the failing stage and exits nonzero. Check model capabilities and project access for provider errors, certificate trust and read/view permissions for Immich errors, and account visibility for empty discovery. Each successful provider response reports its input and output token counts when available.

### Verified run · December 9, 2026

The live CLI command above passed using OpenAI `gpt-6.1-terra` and the configured Immich 3.4.2 installation. All four model calls completed.

| Check | Input tokens | Output tokens |
| --- | ---: | ---: |
| Synthetic image and connectivity | 47 | 26 |
| Tool request | 53 | 15 |
| Tool result | 89 | 13 |
| Immich preview analysis | 279 | 21 |
| **Total** | **468** | **75** |

Counts vary with the model, generated probe and selected image.

## Photograph-based interview

Back up an existing private database before upgrading it. The commands below use the configured SQLite path and a single Immich still. Keep your session ID for later retrieval. The transcript and model replies are private and appear on your terminal when you request them.

```sh
uv run --locked --env-file .env memoir db init
uv run --locked --env-file .env memoir interview start <asset-uuid>
uv run --locked --env-file .env memoir interview reply <session-uuid> --send-context
uv run --locked --env-file .env memoir interview show <session-uuid>
```

Enter the recollection on standard input and finish with Ctrl-D on macOS/Linux. Each `reply` invocation starts a fresh CLI process. Use the same session UUID to continue. `show` reads the transcript, assertions and provenance locally, including partially completed turns. Each `--send-context` invocation authorizes sending this session’s transcript, proposed knowledge and selected preview to the configured model. The current CLI uses the OpenAI adapter. Only the interview request needs the preview. Extraction uses the saved exchange.

The user message commits before photo retrieval or inference. The assistant reply commits before extraction. The assertion batch and extraction completion marker commit together after validation. If a turn is interrupted, use:

```sh
uv run --locked --env-file .env memoir interview retry <session-uuid> --send-context
```

Retry continues the unfinished stage. Previously saved transcript text is immutable. A provider call interrupted before its result commits may be billed again. Automated callers can supply a stable `--request-id` and `--after N` (expected prior turn count) to `reply`. Replaying identical input returns the saved result; a conflicting or stale submission fails.

Run the restart and migration/recovery checks without private configuration:

```sh
uv run --locked pytest tests/integration/test_interview.py
```

The restart test runs the CLI twice in separate spawned interpreters with synthetic photo and model adapters. The production database, migration, extraction validation and context reconstruction paths run in both processes. Session history currently grows with the interview and must fit the configured model’s context limit.

### Review extracted assertions

Back up the private database and run `uv run --env-file .env memoir db init` once to apply the review migration. Existing extractions start at review revision 0. Use the session UUID from `interview start` and select an assertion ID from the listing.

```sh
uv run --env-file .env memoir interview assertions <session-uuid>
uv run --env-file .env memoir interview confirm <session-uuid> <assertion-uuid>
uv run --env-file .env memoir interview reject <session-uuid> <assertion-uuid>
uv run --env-file .env memoir interview correct <session-uuid> <assertion-uuid>
```

Choose one action for the selected assertion. For a correction, enter the full replacement wording on standard input and finish with Ctrl-D. This keeps private wording out of shell history. Confirm accepts the current wording, reject marks it unusable as a fact, and correct records the author's replacement as confirmed. Each action works locally without Immich or an LLM. To change a decision later, review the current wording and issue another action.

The listing includes current wording, review state and revision alongside the extracted claim and its evidence quote. `interview show` includes the complete dated review history, the original turn and the selected photograph reference. To guard an edit against a concurrent change, pass `--after <listed-revision>`; to retry the same edit safely, reuse its `--request-id <uuid>`.

Resume with the usual `interview reply <session-uuid> --send-context` command. The interviewer and extractor receive the latest wording and review state. A correction is attributed to the author. Rejected claims are explicitly marked so the model can reconcile them with the original transcript.
