# M1 — Photograph-Based Memoir Interview

1. Select an existing approved Immich photograph.
2. Retrieve its display image and available metadata.
3. Supply the selected image bytes and context to a qualified multimodal LLM.
4. Conduct a short conversational interview.
5. Ask the LLM to extract structured memoir knowledge.
6. Save the transcript and proposed knowledge with links to immutable evidence.
7. Stop and restart the application.
8. Retrieve the saved material from Memoir by explicit identifiers.
9. Continue the interview with that knowledge and demonstrate a source-linked correction.

**M1.1** qualifies photograph retrieval. Configure the installation identity, scoped key, trusted TLS and one approved still. Run status and the live metadata/preview test against the actual version. Record the version, result and permission scope privately. Synthetic coverage alone leaves this gate open.

**Next increment after M1.1** qualifies one provider/host on synthetic images, with consent before any real data leaves the machine. Demonstrate image delivery and one tool round trip. Then add transactional interview persistence, provenance and a cold-restart acceptance test.

Deferred work includes platform selection, production UI, web frameworks, MCP hosting, multi-user access, cloud deployment, bulk analysis, custom classifiers or facial recognition, vector/RAG or graph infrastructure, multi-agent orchestration and automated chapter generation.
