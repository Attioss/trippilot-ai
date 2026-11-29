# Phase 5: TripPilot AI Streamlit UI

Implemented and validated on **2026-11-29**. All Python execution, installation, tests and checks ran in the existing Docker `app` container as `vscode`. The application uses the real Phase 4 agent and unchanged ingestion/retrieval/RAG infrastructure. No production mock responses, API layer, new Docker service, model change, index rebuild, commit or push was introduced. Final functional evaluation and the assessment load test were not implemented.

## Files

Created the root [streamlit_app.py](../streamlit_app.py), application [theme/configuration](../.streamlit/config.toml), and eight modules under [src/trip_pilot/ui/](../src/trip_pilot/ui/):

| Module | Responsibility |
| --- | --- |
| [__init__.py](../src/trip_pilot/ui/__init__.py) | UI package |
| [app.py](../src/trip_pilot/ui/app.py) | Layout, optional input fields, chat lifecycle and loading |
| [components.py](../src/trip_pilot/ui/components.py) | Answer, itinerary, budget, source/license presentation |
| [execution.py](../src/trip_pilot/ui/execution.py) | Static main graph and actual execution details |
| [presentation.py](../src/trip_pilot/ui/presentation.py) | Pure defensive formatting, price projections, safe links and public metrics |
| [resources.py](../src/trip_pilot/ui/resources.py) | Lazy resource cache, shared lock, real service loading and telemetry settings |
| [state.py](../src/trip_pilot/ui/state.py) | Session-local turns, submission consumption, error handling and clearing |
| [examples.py](../src/trip_pilot/ui/examples.py) | Six example input requests, without prerecorded results |

Created local [CSS](../src/trip_pilot/ui/assets/style.css), [decorative hero/bridge SVG](../src/trip_pilot/ui/assets/hero.html), [presentation/state tests](../tests/test_ui_presentation.py), [Streamlit AppTest tests](../tests/test_streamlit_ui.py), this report, [health observations](ui/health.json), [real-backend AppTest results](ui/live_smoke.json) and [browser observations](ui/browser_smoke.json).

Updated [README](../README.md), [PROJECT_SPEC](../PROJECT_SPEC.md), [AGENTS instructions](../AGENTS.md), [dependency declarations](../pyproject.toml) and [uv lockfile](../uv.lock). No Docker or devcontainer file changed. The VS Code task helper returned “No invocation context”, so the actual server was started directly with the Docker command below; no task file was created.

## Exact launch command

From the repository root, with the existing containers running:

```powershell
docker compose exec -T -u vscode app uv sync --locked
docker compose exec -T -u vscode app uv run streamlit run streamlit_app.py --server.address 0.0.0.0 --server.port 8501 --server.headless true --browser.gatherUsageStats false
```

The app was started successfully and left running on port **8501**. Open the forwarded URL from VS Code's **Ports** view. The existing devcontainer configuration already lists port 8501. No Docker port publishing, container recreation or security adjustment was needed. The application is reachable at `http://localhost:8501` through the active forwarding/browser connection used during validation.

Health check inside Docker:

```powershell
docker compose exec -T -u vscode app uv run python -c "import httpx; r=httpx.get('http://127.0.0.1:8501/_stcore/health', trust_env=False); print(r.status_code, r.text); r.raise_for_status()"
```

Observed result: **HTTP 200, `ok`**. The root page also served HTTP 200 HTML and the real browser completed the Streamlit websocket/session handshake. After a process restart an old browser connection briefly refused requests; opening a fresh browser connection restored access without Docker changes. If this recurs, reopen the VS Code forwarded URL.

## User interface and semantics

The dark navy/teal layout has a Budapest hero, local decorative vector art, six clickable examples, conversational user/assistant messages, optional trip details, loading feedback and conversation clearing. Static assets contain no external images/fonts or JavaScript. Examples cover knowledge, arithmetic, mixed planning, free-admission constraints, conditional budget replanning and clarification. They are real requests; monetary examples explicitly provide assumed user prices rather than current offers. The model still determines the actual execution path and may fail or return partial results.

The sidebar prominently discloses that **requests are independent**. Prior messages are not supplied to the backend as conversation context. Blank optional fields stay absent; supplied sidebar values override extraction. History and associated structured results remain in session state until cleared or the Streamlit session is lost. Clearing removes the transcript/pending request, retaining sidebar settings and shared resources. This is not durable chat storage.

Answer/Itinerary/Budget/Sources tabs display what the backend actually returned. Missing categories have explicit empty states. Day suggestions retain their evidence IDs and source text, with a route/date-feasibility disclaimer. Sources include clickable page/revision/license URLs, attribution, revision ID, heading hierarchy and available original metadata. Historical pricing and opening hours are never presented as independently verified current information.

Budget tables preserve original price strings and explicit units/origins, show known minimum/maximum and ceiling, and list unresolved costs. Unknown line amounts remain **Unknown**. An all-unknown estimate displays **Not priced** rather than a misleading zero subtotal; explicitly supplied free items retain their genuine zero. Incomplete/historical data cannot receive a confirmed within-budget label. Arithmetic coverage remains limited to the enumerated items and supplied assumptions.

All dynamic body/source/user content uses native `st.text`, styled to match the interface. HTML, scripts, Markdown images and arbitrary links are therefore literal text. Source links are separate validated HTTP(S) buttons; embedded credentials and secret-like URL query parameters are rejected. Public JSON diagnostics exclude credential/hidden-reasoning fields, raw exception details and unnecessary local paths. The original backend response remains available without allowing it to execute markup.

## Backend reuse and observability

The root entry point delegates to the UI package; no backend business logic was redesigned. A lazy `st.cache_resource` factory calls the real `load_travel_agent` once per process, reusing the embedding model, index, clients and compiled graphs. A process-local lock serializes agent calls. Inputs/results are copied, and user requests/results are not stored in a global data cache. Individual sessions own their transcript and pending submission.

Each submission has a unique ID and is consumed before resource initialization/execution. Ordinary rerenders cannot replay it. A new explicit submission can intentionally run the same question again. Failed/interrupted consumed submissions are not retried automatically. The loading message explains first-use initialization and serialized execution; it does not fabricate live node progress. Actual events appear only after a result is returned.

The expandable execution view separates a **static reference diagram** of the five main nodes from **actual recorded events**. It displays main order/routes/durations, plan history, completed/pending tasks, tools and inputs/results, nested RAG queries/grades/traces, evidence IDs/text/scores, cache origins, retries/replans, public structured decisions and available token/call metrics. Cached traces are labelled as original executions and excluded from newly reported token/retry totals. Similarity scores are explicitly ranking signals, not confidence probabilities. Hidden chain-of-thought/raw model messages are never displayed.

Request-processing latency includes resource initialization, shared-lock wait and backend invocation, excluding browser/network rendering. The backend's own total is shown separately. Configuration/index changes require restarting the process to refresh cached resources. The session/resource flow diagram is in [README](../README.md#phase-5-trippilot-ai-chatbot); the unchanged combined main/RAG architecture remains documented in the Phase 4 section.

Streamlit **1.67.0** was installed with `docker compose exec -T -u vscode app uv add streamlit`. Locked synchronization resolved **111** packages and checked **108**. CPU PyTorch remained **2.15.0+cpu**. Both existing FAISS artifact checksums matched their manifest, with **2,703 chunks** and unchanged generation fingerprint `709f521ef0598d93244e2765b0350900046b2dbc060f4da1c3c46541da7bc056`. No ingestion or index build ran.

The Streamlit configuration disables usage statistics and advertises localhost, avoiding its startup external-IP lookup. The factory disables existing cloud tracing/telemetry before backend loading. No CORS/XSRF or Docker security settings were changed.

## Actual validation

### Offline tests and checks

| Command, inside app as vscode | Actual result |
| --- | --- |
| `uv run pytest -q` | **298 passed in 7.78s**, including all 248 existing tests |
| Focused UI suites | **50 passed** |
| `uv run ruff check .` | All checks passed |
| `uv run ruff format --check src tests streamlit_app.py` | **61 files** already formatted |
| `uv run mypy src streamlit_app.py` | No issues in **48 source files** |
| `uv sync --locked` | Resolved 111 / checked 108 successfully |

New tests use mocked dependencies and block network connections in the AppTest suite. They cover complete, partial, clarification, unsupported, invalid/model/unavailable/retrieval-error presentations; budget ranges, unknown/free/historical costs and contradictory affordability labels; unsafe URLs/HTML/Markdown; public-metric filtering; session state consumption, copies/isolation, clearing; cached resource initialization; and no execution on ordinary rerenders/sidebar changes. They require no network, Ollama or model download.

### Real-backend AppTest smoke

The final entry point was executed through Streamlit AppTest with the real service and local model. Instrumentation counted real initialization/invocation calls; it did not replace any output. The first example requested clarification; a subsequent question requested Hungarian paintings/fine art. Results are saved in [live_smoke.json](ui/live_smoke.json).

| Request | Actual status | LLM calls | Citations | Backend seconds | Processing seconds |
| --- | --- | ---: | ---: | ---: | ---: |
| How much does it cost? | needs_clarification | 0 | 0 | 0.00346 | 8.08715 |
| Museum with Hungarian paintings | completed | 4 | 2 | 7.39383 | 7.44554 |

The first clarification paid the real factory/import/index initialization cost even though the core agent exited early. Across both requests, extra ordinary reruns, a sidebar edit and clearing, instrumentation recorded **one resource load and two agent invocations**. Rerenders did not increase those counts, and clearing removed the session transcript. Native text rendering preserved the literal source URLs without introducing Markdown auto-links. AppTest is a server-side Streamlit harness, not browser-level validation.

### Actual browser smoke

A real integrated browser connected to the running application and exercised the input examples, loading state, chat transcript, Budget and Sources tabs and execution expander. The budget example displayed **180–210 EUR** against **300 EUR**, with **two LLM calls** and **8.963 seconds backend time** in the initial browser run. Museum retrieval displayed two Hungarian National Gallery citations with **four LLM calls**, valid pinned revision **5434260**, source attribution and the license supplied by the corpus.

The final browser museum request displayed **13.205 seconds processing**, **7.414 seconds backend**, **4 LLM calls**, **4,692 prompt tokens** and **664 output tokens**. It rendered two source citations and the static/actual execution distinction. The final DOM contained **zero malformed escaped links** and valid revision URLs. No page-level horizontal overflow was detected at **390×844**, **1024×768** and **1440×1000**. These are functional/DOM checks, not pixel-diff, cross-browser or accessibility certification. Observations are saved in [browser_smoke.json](ui/browser_smoke.json).

An initial browser test exposed malformed auto-links when source URLs were escaped as Markdown. The producer was changed to native literal text, a regression test was added, and the final browser confirmed the fix. Streamlit emitted a nonfatal data-grid web-worker warning and used main-thread operation. No actual Ollama outage or missing-index event was induced; those paths were tested with mocked dependencies. Production responses were never replaced with prerecorded successes.

## Remaining limits

The UI inherits Phase 4's occasional overplanning/poor retrieval, extractive verbosity, stale source records, unresolved prices and lack of route/date feasibility. English Budapest retrieval is the validated corpus; no multilingual-quality claim is added. Literal response bodies retain their original Markdown-looking citation syntax; the Sources tab provides clean clickable links and excerpts.

There is no conversational memory, durable history, authentication, streaming of live graph nodes, background job/cancellation system, multi-process shared queue or throughput guarantee. The lock can make concurrent users wait, first-use initialization can be noticeable, and large histories with full diagnostics can become slow. Interrupting generation can leave a consumed turn marked running until a later rerender or explicit new request; it is not automatically replayed. Restarting the server resets in-memory resources/sessions and can require reopening the forwarded URL. No automated browser/pixel regression suite, final functional evaluation or 50–200-request assessment load test was implemented. Stop after Phase 5.
