# Working on Memoir

- Keep interviewing, interpretation, contextualization, extraction and writing with the LLM. Introduce deterministic equivalents only with measured justification.
- Preserve the local architecture baseline when supplied. Disclose substantive discrepancies and record significant decisions in docs/adr. State assumptions and scope changes explicitly.
- Keep tools independent of CLI, MCP, UI and inference provider. Qualify access to selected image bytes in the actual conversational host before adopting it.
- Use only documented read operations for the configured Immich version. Authorize all still photographs accessible to the configured Immich account. Honor server restrictions, keep discovery bounded and require separate consent for external inference. Preserve certificate verification, scoped credentials and logical installation identity. Leave Immich storage and database alone.
- Memoir owns its knowledge, evidence and corrections. Use transactions and migrations. Keep origin, review state and uncertainty distinct.
- Treat original documents, photographs, transcripts, exports, database contents, credentials and live diagnostics as private. Keep private material outside Git. Use synthetic fixtures and review the staged diff before publication.
- Maintain automated tests. Run the locked verification sequence in docs/development.md. Real-server tests require explicit opt-in. Keep changes within the requested milestone.
