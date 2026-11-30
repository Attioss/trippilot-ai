"""Safe human-facing presentation of returned answers, itinerary, prices and sources."""

from collections import defaultdict
from typing import Any

import streamlit as st

from trip_pilot.ui.presentation import STATUS, budget_view, plain_markdown, public_data, safe_url


def text(value: object) -> None:
    # Native text never interprets HTML, images, Markdown or automatic URL links.
    st.text(str(value))


def source_links(source: dict[str, Any]) -> None:
    for label, key in (("Source page ↗", "source_url"), ("Pinned revision ↗", "revision_url")):
        url = safe_url(source.get(key))
        if url:
            st.link_button(label, url)
    license_info = source.get("license") or {}
    license_url = safe_url(license_info.get("url"))
    if license_url:
        st.link_button(plain_markdown(license_info.get("name") or "Source license"), license_url)
    elif license_info.get("name"):
        text(license_info["name"])
    text(source.get("attribution") or "Attribution information not returned")
    text(
        f"Revision: {source.get('revision_id', 'not returned')} · "
        f"Section: {' › '.join(source.get('section_path', [])) or 'Lead section'}"
    )


def render_budget(budget: dict[str, Any] | None) -> None:
    if not budget:
        st.info("No budget calculation was returned for this request.")
        return
    view = budget_view(budget)
    if view["status"] == "within_budget":
        st.success(view["label"])
    else:
        st.warning(view["label"])
    left, middle, right = st.columns(3)
    left.metric("Known minimum", view["minimum"])
    middle.metric("Known maximum", view["maximum"])
    right.metric("Budget ceiling", view["ceiling"])
    if budget.get("remaining_min") is not None:
        text(
            f"Remaining after known costs: {budget['remaining_min']}–{budget['remaining_max']} {budget.get('currency', '')}. Unknown or unlisted costs may reduce this remainder."
        )
    if view["rows"]:
        st.dataframe(view["rows"], hide_index=True, width="stretch")
    if view["unknown"]:
        st.warning(
            "Unresolved costs are not included in the known subtotal. Complete affordability is not confirmed."
        )
        for label in view["unknown"]:
            text(f"• {label}")
    text(budget.get("coverage") or "Coverage was not returned.")
    st.caption(
        "Supplied prices are assumptions. Historical Wikivoyage prices are not verified current offers. No automatic exchange rates are applied."
    )
    for assumption in budget.get("assumptions", []):
        text(assumption)


def render_itinerary(citations: list[dict[str, Any]]) -> None:
    days: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for citation in citations:
        if isinstance(citation.get("day"), int):
            days[citation["day"]].append(citation)
    if not days:
        st.info(
            "No day-by-day itinerary was returned. Informational answers do not require an itinerary."
        )
        return
    st.caption(
        "Source-backed day suggestions, not a verified route. Timing, proximity, opening hours and availability have not been checked."
    )
    for day, entries in sorted(days.items()):
        st.subheader(f"Day {day}")
        for citation in entries:
            with st.container(border=True):
                names = list(
                    dict.fromkeys(
                        source.get("listing", {}).get("fields", {}).get("name", "")
                        for source in citation.get("sources", [])
                    )
                )
                text(" · ".join(name for name in names if name) or "Source-backed suggestion")
                text(citation.get("claim") or citation.get("quote", ""))
                st.caption(f"Evidence ID: {citation.get('evidence_id', 'not returned')}")


def render_sources(citations: list[dict[str, Any]]) -> None:
    if not citations:
        st.info(
            "No factual source citations were returned. Supplied-price arithmetic does not require Wikivoyage citations."
        )
        return
    st.caption(
        "Pinned revisions show what the agent actually used. Community-maintained prices and hours may be outdated."
    )
    for index, citation in enumerate(citations, start=1):
        with st.container(border=True):
            st.caption(f"EVIDENCE {index} · {citation.get('evidence_id', 'not returned')}")
            text(citation.get("quote", ""))
            for source in citation.get("sources", []):
                text(source.get("page_title") or "Source title not returned")
                source_links(source)
            with st.expander(f"Source metadata {index}"):
                st.json(public_data(citation.get("sources", [])), expanded=False)


def render_result(result: dict[str, Any]) -> None:
    status = result.get("status", "model_error")
    label, severity = STATUS.get(status, ("Result status unavailable", "warning"))
    getattr(st, severity)(label)
    response = result.get("response") or {}
    citations = response.get("citations") or []
    answer_tab, itinerary_tab, budget_tab, source_tab = st.tabs(
        ["Answer", "Itinerary", "Budget", "Sources"]
    )
    with answer_tab:
        if severity == "error":
            text(
                "The local backend could not complete the request. Your question is preserved above; check the local service status and retry the full request."
            )
        else:
            text(result.get("final_answer") or "The agent returned no final response.")
        if citations:
            st.caption(
                "Clickable source pages, pinned revisions and license details are available in Sources."
            )
        constraints = result.get("constraints") or []
        assumptions = result.get("assumptions") or []
        if constraints or assumptions or result.get("details"):
            with st.expander("Your constraints & assumptions"):
                for title, values in (
                    ("Explicit constraints", constraints),
                    ("Recorded assumptions", assumptions),
                ):
                    st.caption(title)
                    if values:
                        for value in values:
                            text(f"• {value}")
                    else:
                        text("None recorded.")
                st.json(public_data(result.get("details", {})), expanded=False)
        if response.get("unverified_constraints"):
            st.warning("Some requested constraints could not be verified.")
            for constraint in response["unverified_constraints"]:
                text(constraint)
        if response.get("rejected_selections"):
            st.caption(
                "Unsupported response selections were removed; details are in the recorded execution data."
            )
    with itinerary_tab:
        render_itinerary(citations)
    with budget_tab:
        render_budget(response.get("budget"))
    with source_tab:
        render_sources(citations)
