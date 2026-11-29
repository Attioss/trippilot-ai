# syntax=docker/dockerfile:1
FROM ghcr.io/astral-sh/uv:0.12.5@sha256:e85be844203885286c60ffad8a858d48afb6c5a5c237ca0e67f12e74b8f174b1 AS uv
FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS runtime
COPY --from=uv /uv /uvx /usr/local/bin/
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 \
    UV_PROJECT_ENVIRONMENT=/opt/trip-pilot-venv UV_LINK_MODE=copy \
    UV_PYTHON_DOWNLOADS=never UV_NO_CACHE=1 \
    HF_HUB_DISABLE_TELEMETRY=1 DO_NOT_TRACK=1 \
    LANGCHAIN_TRACING=false LANGCHAIN_TRACING_V2=false LANGSMITH_TRACING=false
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 \
    && rm -rf /var/lib/apt/lists/* \
    && groupadd --gid 1000 vscode && useradd --uid 1000 --gid 1000 --create-home vscode \
    && mkdir -p /app/data/models /opt/trip-pilot-venv \
    && chown -R vscode:vscode /app /opt/trip-pilot-venv
WORKDIR /app
COPY --chown=vscode:vscode pyproject.toml uv.lock ./
USER vscode
RUN uv sync --locked --no-dev --no-install-project
COPY --chown=vscode:vscode src ./src
COPY --chown=vscode:vscode streamlit_app.py ingestion.toml retrieval.toml agentic_rag.toml travel_agent.toml ./
COPY --chown=vscode:vscode .streamlit ./.streamlit
COPY --chown=vscode:vscode data/raw /opt/trip-pilot-seed/raw
COPY --chown=vscode:vscode data/processed /opt/trip-pilot-seed/processed
COPY --chown=vscode:vscode data/index /opt/trip-pilot-seed/index
COPY --chown=vscode:vscode data/LICENSE.md /opt/trip-pilot-seed/LICENSE.md
RUN uv sync --locked --no-dev
EXPOSE 8501
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["uv", "run", "--no-sync", "python", "-m", "trip_pilot.deployment", "health"]
CMD ["uv", "run", "--no-sync", "python", "-m", "trip_pilot.deployment", "serve"]
