## Historical Phase 8 review

Reviewed against the Phase 8 delivery scope. This is a focused source/runtime review,
not penetration testing, a comprehensive dependency vulnerability audit or independent
functional certification. No critical/high correctness or security blocker was
identified in the inspected paths. Existing limitations are retained, not hidden.

| Severity | Finding | Disposition and evidence |
| --- | --- | --- |
| High, delivery blocker (resolved) | No root production Dockerfile or clean CPU-capable launch path existed. Development Compose required NVIDIA and a repository bind mount/host-backed environment. | Added separate digest-pinned production packaging, non-root app, isolated volumes, model/data readiness and CPU default. Clean staging build/startup evidence in delivery report. Development files unchanged. |
| High, reproducibility blocker (resolved) | Windows Git warned that LF would become CRLF; automatic conversion of checksummed documents/JSONL/raw results could invalidate a fresh checkout's index and evidence hashes. | Added `.gitattributes`: LF for code/configuration, exact-byte preservation for source snapshots, processed/index and assessment artifacts; native vectors are binary. Verified effective Git attributes without staging or rewriting the artifacts. |
| Medium, reproducibility (resolved) | Generic `uv run` in the first packaging attempt rebuilt editable project metadata at startup, potentially requiring build-backend downloads. | Image installs locked dependencies at build; runtime uses `uv run --no-sync`. Final image startup/health were rerun. No inference behavior changed. |
| Medium, answer quality (open) | f15 analyzer/plan requests invalid knowledge work for an unknown-price arithmetic-only request, failing before calculation. | Preserve assessed behavior and disclose the provisional failure. Calculator unit/range/unknown tests pass; no current-price or zero-cost fabrication. Owner should decide whether this quality gap is acceptable. |
| Medium, retrieval/planning quality (open) | Semantic similarity can return unrelated or incomplete evidence; free/viewpoint and multi-day coverage can remain weak. Exact quotes do not establish relevance or current truth. | Historical raw cases and all partial/fail results retained. No accuracy claim; independent human review pending. No unmeasured tuning in packaging. |
| Medium, deployment scope (accepted for local assessment) | No authentication, distributed request queue or multi-process global execution limiter; app instance lock serializes its own requests only. | Bind Streamlit to 127.0.0.1; do not publish this configuration as an internet-facing service. Sequential benchmark does not establish concurrency capacity. |
| Medium, runtime limits (documented) | Call allowance bounds decision attempts, not wall-clock time or total token usage. CPU calls may hit the existing 90-second timeout. | Existing request-local limits, bounded tasks/replans/retries and explicit partials retained. CPU mode is available; GPU measurements are not transferable. |
| Low, maintenance (documented) | Active index fingerprint appears explicitly in ignore policies; changing model/corpus/index requires updating both exceptions. | Retain assessed generation only and document regeneration/update policy. Manifest verifies checksums/configuration before native FAISS decoding. |
| Low, software supply chain (documented) | Python/uv/Ollama images are pinned, but apt Bookworm runtime packages use live repositories; no full CVE certification or cross-platform wheel certification. | Record digests/lock/runtime evidence; owner must review advisories before deployment beyond assessment. No false byte-identical OS-layer claim. |
| Owner action | Application code has no selected distribution license; provisional functional results lack independent human sign-off. | Data attribution/ShareAlike notice added separately; do not apply its license to code implicitly. Owner review packet and artifact policy supplied before public GitHub publication. |

## Inspected controls

- **Main graph/routing/state:** [graph](../../src/trip_pilot/agent/graph.py),
  [schemas](../../src/trip_pilot/agent/schemas.py), [planning policy](../../src/trip_pilot/agent/planning.py).
  Validated plans select tools and reject invalid dependency/order/cost IDs. Conditional
  pending-task, validation and replan edges have finite task/replan/recursion bounds.
  Optional costs may be removed only after over-budget validation and explicit authorization.
- **Nested RAG:** [graph](../../src/trip_pilot/agentic_rag/graph.py),
  [schemas](../../src/trip_pilot/agentic_rag/schemas.py). Original question/constraints remain;
  short model IDs map strictly to full evidence IDs; relevance/sufficiency/free checks are
  separate; retries and context are bounded. Errors preserve earlier accepted evidence.
- **Isolation/accounting:** [limits](../../src/trip_pilot/agentic_rag/limits.py) uses a
  ContextVar reset in `finally`; [execution-limit tests](../../tests/test_execution_limits.py)
  cover shared nested budgets, separate requests/threads, cached accounting, unchanged
  context and continued arithmetic. UI stores messages/results per session and caches only
  shared resources behind a lock. Raw hidden model messages are never retained.
- **Grounding/injection:** [selection validation](../../src/trip_pilot/agent/grounding.py)
  requires exact quotes from presented evidence and valid days; prompts label source text
  untrusted, and outputs cannot execute arbitrary tools/code. This reduces instruction
  injection impact but does not certify resistance to every adversarial document. Dynamic
  UI content is literal text/JSON; URL projection rejects scripts/credentials. Only static
  repository-owned CSS/HTML is executed by Streamlit.
- **Arithmetic:** [calculator](../../src/trip_pilot/agent/budget.py) uses bounded Decimal
  amounts, explicit scope/units, interval propagation and supplied rates only. Unknown
  values remain null and invalidate definitive whole-trip affordability. Historical
  origin is distinguished; [budget tests](../../tests/test_budget.py) exercise edge cases.
- **Configuration/errors:** main/RAG/retrieval dataclasses validate bounds, model/revision
  and endpoint. Production checks the assessed digest, downloaded embedding descriptor,
  manifest-selected corpus and active index before serving. Missing/corrupt inputs do
  not silently yield an empty index. Initialization never overwrites existing data.
- **Local resources/reuse:** [factory](../../src/trip_pilot/agent/service.py) constructs the
  retriever/index/CPU model once; nodes use injected interfaces. External tracing is disabled
  in factory, UI and adapter; Ollama client ignores proxy environment settings. Initial public
  dependency/weight downloads remain explicit network operations. No paid API is used.
- **Persistence:** [corpus](../../src/trip_pilot/rag/corpus.py) and
  [index](../../src/trip_pilot/rag/index.py) validate path containment, identity and checksums.
  No pickle is deserialized. Checksums detect corruption, not maliciously replaced trusted
  distributions. Serve only artifacts from this reviewed checkout or other trusted builds.
- **Complexity/dead code:** no unrelated refactor/removal was justified. Existing prompt,
  graph, calculator, embedding and UI behavior was left intact; new code concerns production
  initialization and offline owner-review evidence only.

Historical benchmark source/config hashes remain applicable to agent inference. New
packaging and Python patch environment are separately documented and smoke-tested;
the Phase 7 latency table remains the original measured run, not a production-image benchmark.
