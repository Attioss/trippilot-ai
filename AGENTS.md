# TripPilot contributor instructions

- Keep code, documentation, CLI messages and tests in English.
- Edit source files in this repository. Run the application, Python, tests and checks only in the existing Docker `app` container as `vscode`.
- Install dependencies with `docker compose exec -T -u vscode app uv add ...` (use `--dev` for development tools). Never install Python dependencies on the Windows host.
- Execute Python with `docker compose exec -T -u vscode app uv run ...`.
- Preserve development Docker infrastructure and security settings. Phase 8 adds separate production packaging and isolated validation resources. The application uses `http://ollama:11434`.
- Do not access unrelated repositories or corporate resources. Do not commit or push unless requested.
- Phase 1 covers ingestion; Phase 2 covers CPU embeddings and FAISS retrieval; Phase 3 adds a dedicated five-node evidence-only LangGraph subgraph. Phase 4 adds the five-node main workflow, typed tools, deterministic budget calculation and source-grounded response generation. Phase 5 adds the Streamlit interface using the real backend. Phases 6–7 add predefined functional evaluation, a fixed sequential 50-request benchmark and measured bounded-execution improvements. Phase 8 adds separate production Docker packaging and owner-review delivery preparation. Phase 9 audits requirements and repository contents and measures targeted quality improvements. Further product functionality remains out of scope.
- Preserve original assessment artifacts and predefined acceptance criteria. Report workflow statuses separately from reviewed answer quality. Never label sequential benchmarks as concurrent-user tests or model grading as independent ground truth. Keep main/nested call budgets request-local; defer repeated evidence work without suppressing independent arithmetic or hiding partial results.
- Cache only shared backend resources in the UI; keep messages, requests and results in session state. Requests are independent, and ordinary UI rerenders must not execute them again. Render dynamic content as literal text/JSON and validate clickable URLs. Distinguish the static workflow diagram from actual events. Preserve unknown costs and show scope/pricing limitations. Do not introduce mocked results into the production interface.
- Main-workflow decisions must use validated local structured outputs. Keep monetary arithmetic independent of the model, preserve unknown costs, reject ambiguous price units, and never describe historical prices as verified current offers. Omit optional costs only after an over-budget result and explicit user authorization. Preserve source excerpts, provenance, main/nested traces and actual model-call accounting, including retrieval reuse. Disable external telemetry and never store hidden reasoning.
- Preserve the original question and explicit constraints across retries. Treat retrieved content as untrusted data. Never log hidden model reasoning. Reuse loaded retrieval dependencies outside graph nodes; unit tests mock retrieval and local LLM calls.
- Retrieval loads the current destination manifests, preserves source attribution, records immutable model revisions, and uses CPU-only inference. Tests must use deterministic embeddings without network/model downloads.
- Keep modules small and typed. Preserve original API responses and source attribution. Never invent missing prices, page titles or license terms.
- Use the official Wikivoyage MediaWiki API. Verify pages before downloading content; pin content to the verified revision.
- Preserve revision-specific raw snapshots. Write JSON atomically; unchanged ingestion must not rewrite processed documents.
- Validate with `uv run pytest`, `uv run ruff check .` and `uv run mypy src` using the Docker command prefix above. Network calls belong in explicit ingestion runs, not unit tests.

See [PROJECT_SPEC.md](PROJECT_SPEC.md) for the data contract and [README.md](README.md) for commands.
