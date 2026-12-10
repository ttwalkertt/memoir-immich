# M1 — Photograph-Based Memoir Interview

1. Select an account-accessible Immich photograph.
2. Retrieve its display image and available metadata.
3. After separate authorization for external inference, supply the selected image bytes and context to a qualified multimodal LLM.
4. Conduct a short conversational interview.
5. Ask the LLM to extract structured memoir knowledge.
6. Save the transcript and proposed knowledge with links to immutable evidence.
7. Stop and restart the application.
8. Retrieve the saved material from Memoir by explicit identifiers.
9. Continue the interview with that knowledge and demonstrate a source-linked correction.

**M1.1** qualifies photograph retrieval. Configure the installation identity, scoped key, trusted TLS and an account with at least one discoverable still photograph. Run status and the opt-in discovery/metadata/preview test against the actual version. Record the version, result and permission scope privately. Synthetic coverage alone leaves this gate open.

**Provider qualification** has passed through the CLI for one configured OpenAI model, including synthetic vision, a tool round trip and one authorized Immich preview. See the [recorded run](development.md#end-to-end-smoke-test). The persistence increment now rebuilds the model context from the selected SQLite session. An offline CLI acceptance test starts a second process, supplies the earlier transcript and proposed knowledge to a fresh model double, and records a source-linked correction. The author can locally confirm, reject and correct extracted assertions. A separate cold-restart test verifies review decisions reach both the resumed interview and subsequent extraction.

Deferred work includes platform selection, production UI, web frameworks, MCP hosting, multi-user access, cloud deployment, bulk analysis, custom classifiers or facial recognition, vector/RAG or graph infrastructure, multi-agent orchestration and automated chapter generation.
