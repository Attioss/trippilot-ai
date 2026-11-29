"""Observable execution data only. The diagram is explicitly static reference material."""

from typing import Any

import streamlit as st

from trip_pilot.ui.components import source_links, text
from trip_pilot.ui.presentation import node_rows, public_data, usage

MAIN_GRAPH = """digraph Main {
graph [rankdir=LR, bgcolor="transparent", pad="0.2"];
node [shape=box, style="rounded,filled", fillcolor="#15273A", color="#65DFC0", fontcolor="#E8EDF5", fontname="Arial"];
edge [color="#94A3B8", fontcolor="#94A3B8", fontsize=10];
analyze_request -> plan_subtasks [label="valid"];
analyze_request -> generate_response [label="early exit"];
plan_subtasks -> execute_tools [label="valid plan"];
plan_subtasks -> generate_response [label="invalid / no progress"];
execute_tools -> execute_tools [label="pending tasks"];
execute_tools -> validate_results [label="done / terminal"];
validate_results -> plan_subtasks [label="bounded replan"];
validate_results -> generate_response [label="complete / partial / stop"];
}"""


def render_execution(result: dict[str, Any], *, processing_seconds: float | None = None) -> None:
    with st.expander("Execution details · inspect the agent", expanded=False):
        st.subheader("Main LangGraph workflow")
        st.caption(
            "STATIC ARCHITECTURE REFERENCE · This diagram shows possible routes, not what ran for this request."
        )
        st.graphviz_chart(MAIN_GRAPH, width="stretch")
        reported = usage(result)
        a, b, c, d = st.columns(4)
        seconds = result.get("duration_seconds")
        displayed_seconds = processing_seconds if processing_seconds is not None else seconds
        a.metric(
            "Request latency" if processing_seconds is not None else "Agent latency",
            f"{displayed_seconds:.3f} s"
            if isinstance(displayed_seconds, (float, int))
            else "Not reported",
        )
        if processing_seconds is not None and isinstance(seconds, (float, int)):
            st.caption(
                f"Backend workflow: {seconds:.3f} s. Request processing includes resource initialization and queue wait; browser/network rendering is excluded."
            )
        b.metric("LLM calls", str(result.get("llm_calls", "Not reported")))
        c.metric("Main replans", str(result.get("replan_count", "Not reported")))
        d.metric("Nested RAG retries", str(reported["retries"]))
        st.caption(
            f"Reported prompt tokens: {reported['prompt'] if reported['prompt'] is not None else 'not available'} · "
            f"Reported output tokens: {reported['output'] if reported['output'] is not None else 'not available'}. "
            "Cached traces are excluded from new-call and token totals; token metrics may be incomplete."
        )
        tabs = st.tabs(
            ["Node events", "Plan & tools", "Nested RAG", "Evidence", "Public decisions"]
        )
        with tabs[0]:
            st.caption(
                "ACTUAL EXECUTED EVENTS · Backend order, recorded routes and measured durations."
            )
            events = result.get("trace") or []
            if events:
                st.dataframe(node_rows(events), hide_index=True, width="stretch")
            else:
                st.info("No node events were returned.")
            st.json(
                public_data({"trace": events, "validation": result.get("validation", [])}),
                expanded=False,
            )
        with tabs[1]:
            for index, plan in enumerate(result.get("plans", [])):
                st.caption(f"PLAN {index + 1}")
                st.json(public_data(plan), expanded=False)
            st.caption("Completed and pending subtasks")
            st.json(
                public_data(
                    {"completed": result.get("completed", []), "pending": result.get("pending", [])}
                ),
                expanded=False,
            )
            for index, tool in enumerate(result.get("tool_results", []), start=1):
                name = tool.get("task", {}).get("tool", "Unknown tool")
                st.subheader(f"{index}. {name}")
                duration = tool.get("duration_seconds")
                st.caption(
                    f"Success: {tool.get('success', 'not reported')} · Duration: {duration:.3f} s"
                    if isinstance(duration, (float, int))
                    else "Duration not reported"
                )
                if tool.get("cached"):
                    st.info(
                        f"Reused result {tool.get('cache_origin_result')}; zero new LLM calls. Original nested timings belong to the earlier invocation."
                    )
                st.json(
                    public_data({"input": tool.get("input", {}), "result": tool.get("output", {})}),
                    expanded=False,
                )
        with tabs[2]:
            found = False
            for index, tool in enumerate(result.get("tool_results", []), start=1):
                if tool.get("task", {}).get("tool") != "travel_knowledge":
                    continue
                found = True
                rag = tool.get("output", {})
                st.caption(f"KNOWLEDGE TASK {index} · Status: {rag.get('status', 'not returned')}")
                if tool.get("cached"):
                    st.caption("REUSED HISTORICAL TRACE · Not a new subgraph execution.")
                else:
                    st.caption("ACTUAL NESTED SUBGRAPH EXECUTION")
                st.dataframe(node_rows(rag.get("trace", [])), hide_index=True, width="stretch")
                st.json(
                    public_data(
                        {
                            "queries": rag.get("queries", []),
                            "retry_count": rag.get("retry_count"),
                            "retrieval_attempts": rag.get("retrieval_attempts"),
                            "grades": rag.get("grades", []),
                            "trace": rag.get("trace", []),
                        }
                    ),
                    expanded=False,
                )
            if not found:
                st.info("The knowledge tool was not executed for this request.")
        with tabs[3]:
            st.caption(
                "Cosine similarities are ranking signals, not probabilities or factual confidence. Evidence can remain insufficient or historical."
            )
            for item in result.get("evidence", []):
                text(f"Chunk ID: {item.get('chunk_id', 'not returned')}")
                score = item.get("score")
                st.caption(
                    f"Similarity: {score:.4f}"
                    if isinstance(score, (float, int))
                    else "Similarity not returned"
                )
                text(item.get("text", ""))
                for source in item.get("sources", []):
                    source_links(source)
                st.json(public_data(item), expanded=False)
            if not result.get("evidence"):
                st.info("No accepted or partially accepted evidence was returned.")
        with tabs[4]:
            st.caption(
                "Validated analysis, plans, sourced claims and grounding checks are public decisions. No hidden chain-of-thought or raw model messages are displayed."
            )
            st.json(
                public_data(
                    {
                        "analysis": result.get("analysis", {}),
                        "llm_events": result.get("llm_events", []),
                        "rejected_selections": result.get("response", {}).get(
                            "rejected_selections", []
                        ),
                    }
                ),
                expanded=False,
            )
