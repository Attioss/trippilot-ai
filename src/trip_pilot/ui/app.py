"""Streamlit layout and submission lifecycle; business decisions belong to the existing agent."""

from pathlib import Path
from time import perf_counter
from typing import Any

import streamlit as st

from trip_pilot.ui.components import render_result, text
from trip_pilot.ui.examples import EXAMPLES
from trip_pilot.ui.execution import render_execution
from trip_pilot.ui.resources import disable_telemetry, get_agent_resource
from trip_pilot.ui.state import (
    CLARIFICATION,
    HISTORY,
    cancel_clarification,
    clear_conversation,
    finish_request,
    friendly_error,
    initialize,
    queue_request,
    take_request,
)

ASSETS = Path(__file__).parent / "assets"


def sidebar() -> dict[str, Any]:
    with st.sidebar:
        st.markdown("## 🧭 TripPilot AI")
        st.caption("A local travel planning companion")
        st.divider()
        if st.button("＋ New conversation", key="clear_conversation", width="stretch"):
            clear_conversation(st.session_state)
            st.rerun()
        st.markdown("### Your travel workspace")
        st.info("Budapest · English Wikivoyage corpus")
        st.caption(
            "Requests are independent except while a clarification is pending. Reply naturally to answer that question. Cancel the clarification or start a new conversation for an unrelated request. Previous completed turns are not sent to the agent."
        )
        details: dict[str, Any] = {}
        with st.expander("Optional trip details"):
            st.caption(
                "Only supplied values are sent. Leave these blank to let your request specify the details."
            )
            destination = st.text_input(
                "Destination override",
                placeholder="From your question; Budapest by default",
                key="destination",
            )
            days = st.number_input("Days", min_value=1, max_value=3660, value=None, key="days")
            travelers = st.number_input(
                "Travelers", min_value=1, max_value=1000, value=None, key="travelers"
            )
            dates = st.text_input(
                "Travel dates", placeholder="Optional, as stated by you", key="dates"
            )
            budget = st.text_input(
                "Budget ceiling", placeholder="Amount only, e.g. 200", key="budget"
            )
            currency = st.selectbox(
                "Budget currency", ["Not specified", "EUR", "HUF", "USD", "GBP"], key="currency"
            )
            constraints = st.text_area(
                "Explicit constraints", placeholder="One per line, maximum five", key="constraints"
            )
            allow_optional = st.checkbox(
                "Allow removing explicitly optional costs if over budget", key="allow_optional"
            )
            for key, value in (
                ("destination", destination.strip()),
                ("days", days),
                ("travelers", travelers),
                ("dates", dates.strip()),
                ("budget", budget.strip()),
            ):
                if value is not None and value != "":
                    details[key] = value
            if currency != "Not specified":
                details["currency"] = currency
            if constraints.strip():
                details["constraints"] = [
                    item.strip() for item in constraints.splitlines() if item.strip()
                ]
            if allow_optional:
                details["allow_drop_optional"] = True
        st.divider()
        st.caption("LOCAL INFERENCE")
        st.markdown("**Qwen3 8B** · CPU MiniLM · FAISS")
        st.caption(
            "Source-grounded suggestions. Historical prices and hours are not current verification. No bookings or automatic currency conversion."
        )
    return details


def examples() -> dict[str, Any] | None:
    st.markdown("### A few ways to begin")
    st.caption(
        "Each example submits a real request. Budget examples contain explicitly assumed prices, not current travel offers."
    )
    selected = None
    for offset in (0, 3):
        columns = st.columns(3)
        for column, example in zip(columns, EXAMPLES[offset : offset + 3], strict=True):
            with column, st.container(border=True):
                st.markdown(example["icon"])
                st.caption(example["path"])
                if st.button(example["label"], key=f"example_{example['id']}", width="stretch"):
                    selected = {
                        key: value
                        for key, value in example.items()
                        if key in {"question", "constraints", "allow_drop_optional"}
                    }
    return selected


def main() -> None:
    disable_telemetry()
    st.set_page_config(
        page_title="TripPilot AI · Your local travel companion", page_icon="🧭", layout="wide"
    )
    # Only repository-owned static HTML/CSS is trusted. Dynamic data always uses literal text/JSON.
    st.html((ASSETS / "style.css").read_text(encoding="utf-8"))
    initialize(st.session_state)
    details = sidebar()
    st.caption("TRIPPILOT AI / LOCAL TRAVEL INTELLIGENCE")
    if not st.session_state[HISTORY]:
        st.html((ASSETS / "hero.html").read_text(encoding="utf-8"))
        selected = examples()
        if selected:
            merged = {**selected, **details}
            merged["constraints"] = list(
                dict.fromkeys([*selected.get("constraints", []), *details.get("constraints", [])])
            )
            queue_request(st.session_state, merged)
    else:
        st.title("Your Budapest travel notebook")
        st.caption("Every response keeps its own sources, budget and observable execution record.")
    for turn in st.session_state[HISTORY]:
        with st.chat_message("user", avatar="👤"):
            text(turn.get("display_question", turn["request"].get("question", "")))
        with st.chat_message("assistant", avatar="🧭"):
            if turn["state"] == "error":
                st.error(turn["error"])
            elif turn["result"] is not None:
                render_result(turn["result"])
                render_execution(turn["result"], processing_seconds=turn.get("ui_duration_seconds"))
            else:
                st.info(
                    "This request was submitted and will not be replayed on rerun. If execution was interrupted, clear the conversation or submit a new request."
                )
    if st.session_state[CLARIFICATION]:
        st.info("Awaiting your clarification. Your next message continues the request below.")
        text(st.session_state[CLARIFICATION]["target"]["question"])
        if st.button("Cancel pending request / start a new request", key="cancel_clarification"):
            cancel_clarification(st.session_state)
            st.rerun()
    question = st.chat_input(
        "Ask about Budapest, a day plan, or your own travel costs…",
        max_chars=1800,
        key="chat_question",
    )
    if question and question.strip():
        try:
            queue_request(st.session_state, {"question": question.strip(), **details})
        except ValueError as exc:
            st.warning(str(exc))
    turn = take_request(st.session_state)
    if turn is not None:
        started = perf_counter()
        with st.status("TripPilot is working on your request…", expanded=True) as progress:
            st.write(
                "Loading shared local resources if needed, then running the existing agent. First-use initialization can take longer."
            )
            st.caption(
                "The shared local workflow is serialized. Actual tools, routes and node timings appear after completion; no intermediate reasoning is displayed."
            )
            try:
                resource = get_agent_resource()
            except Exception as exc:
                turn.update({"error": friendly_error(exc), "state": "error"})
            else:
                finish_request(st.session_state, turn, resource)
            turn["ui_duration_seconds"] = perf_counter() - started
            progress.update(
                label="Request recorded"
                if turn["state"] == "done"
                else "Request could not complete",
                state="complete" if turn["state"] == "done" else "error",
                expanded=False,
            )
        st.rerun()
