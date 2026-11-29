"""Pure, defensive projections of actual backend output. No business arithmetic."""

import re
from decimal import Decimal, InvalidOperation
from typing import Any
from urllib.parse import parse_qsl, urlsplit

STATUS = {
    "completed": ("Workflow completed · check evidence and cost coverage", "success"),
    "partial": ("Partial answer · some checks remain unresolved", "warning"),
    "needs_clarification": ("More detail needed", "info"),
    "unsupported_destination": ("Destination not supported", "warning"),
    "invalid_input": ("Request could not be validated", "error"),
    "model_unavailable": ("Local model unavailable", "error"),
    "model_error": ("Model response could not be validated", "error"),
    "retrieval_error": ("Local evidence could not be retrieved", "error"),
}


def plain_markdown(value: object) -> str:
    """Escape small Markdown labels; body content uses native text to prevent auto-linking."""
    text = str(value).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
    return re.sub(r"([\\`*_{}\[\]()#+.!|~-])", r"\\\1", text)


def safe_url(value: object) -> str | None:
    if not isinstance(value, str) or any(character.isspace() for character in value):
        return None
    try:
        parsed = urlsplit(value)
        if (
            parsed.scheme not in {"https", "http"}
            or not parsed.hostname
            or parsed.username
            or parsed.password
        ):
            return None
        if any(
            re.search(r"token|secret|password|api_?key", key, re.I)
            for key, _ in parse_qsl(parsed.query)
        ):
            return None
        return value
    except ValueError:
        return None


def public_data(value: Any) -> Any:
    """Project observable business events; omit credentials, hidden reasoning and local paths."""
    blocked = {
        "reasoning",
        "reasoning_content",
        "chain_of_thought",
        "thinking",
        "raw",
        "raw_response",
        "environment",
        "endpoint",
        "base_url",
        "raw_path",
        "path",
        "stack",
        "traceback",
        "errors",
        "error",
    }
    if isinstance(value, dict):
        return {
            key: public_data(item)
            for key, item in value.items()
            if str(key).casefold() not in blocked
            and not re.search(
                r"password|secret|credential|authorization|api_?key|access_token|refresh_token",
                str(key),
                re.I,
            )
        }
    if isinstance(value, list):
        return [public_data(item) for item in value]
    return value


def amount(value: object, currency: str = "") -> str:
    if value is None:
        return "Unknown"
    try:
        parsed = Decimal(str(value))
        if not parsed.is_finite():
            return "Unknown"
        return f"{parsed:,f} {currency}".strip()
    except InvalidOperation:
        return "Unknown"


def budget_view(budget: dict[str, Any]) -> dict[str, Any]:
    currency = budget.get("currency") or ""
    rows = []
    unknown = []
    historical = False
    for item in budget.get("itemized", []):
        unresolved = item.get("total_min") is None or item.get("total_max") is None
        if unresolved:
            unknown.append(item.get("label") or item.get("id") or "Unresolved item")
        historical = historical or item.get("origin") == "historical_source"
        rows.append(
            {
                "Item": item.get("label", ""),
                "Known minimum": amount(item.get("total_min"), currency),
                "Known maximum": amount(item.get("total_max"), currency),
                "Original price": item.get("original_price") or "Not supplied",
                "Price currency": item.get("currency") or "Not stated",
                "Unit": item.get("unit", "unknown").replace("_", " "),
                "Quantity": str(item.get("quantity", "Not supplied")),
                "Unresolved reason": item.get("unknown_reason") or "",
                "Origin": item.get("origin", "unknown"),
            }
        )
    incomplete = bool(unknown or budget.get("unknown_costs") or not rows)
    labels = {
        "within_budget": "Within budget for the enumerated items only",
        "over_budget": "Known costs exceed the budget",
        "range_overlaps_budget": "Price range crosses the budget ceiling",
        "partially_priced": "Partially priced · affordability is not confirmed",
        "historical_estimate": "Historical estimate · current affordability is unverified",
        "priced_no_budget": "Known prices · no budget ceiling supplied",
        "invalid": "Calculation needs clarification",
    }
    status = budget.get("status", "invalid")
    if status == "within_budget" and (incomplete or historical):
        status = "partially_priced" if incomplete else "historical_estimate"
    known = any(
        item.get("total_min") is not None and item.get("total_max") is not None
        for item in budget.get("itemized", [])
    )
    return {
        "label": labels.get(status, "Budget status unavailable"),
        "status": status,
        "minimum": amount(budget.get("known_subtotal_min"), currency) if known else "Not priced",
        "maximum": amount(budget.get("known_subtotal_max"), currency) if known else "Not priced",
        "ceiling": amount(budget.get("budget"), currency)
        if budget.get("budget") is not None
        else "Not supplied",
        "rows": rows,
        "unknown": unknown,
        "incomplete": incomplete,
    }


def node_rows(trace: list[dict[str, Any]]) -> list[dict[str, Any]]:
    return [
        {
            "Order": event.get("order"),
            "Node": event.get("node"),
            "Route": event.get("route"),
            "Duration (ms)": round(event.get("duration_seconds", 0) * 1000, 3),
            "Replan / retry": event.get("replan_count", event.get("retry_count", 0)),
            "Chunk IDs": ", ".join(event.get("chunk_ids", [])),
        }
        for event in trace
    ]


def usage(result: dict[str, Any]) -> dict[str, int | None]:
    prompt: int | None = None
    output: int | None = None
    metrics = [event.get("metrics", {}) for event in result.get("llm_events", [])]
    retries = 0
    for tool in result.get("tool_results", []):
        if tool.get("task", {}).get("tool") != "travel_knowledge" or tool.get("cached"):
            continue
        rag = tool.get("output", {})
        retries += rag.get("retry_count", 0)
        metrics.extend(
            event.get("details", {}).get("model_metrics", {}) for event in rag.get("trace", [])
        )
    for metric in metrics:
        if isinstance(metric.get("prompt_eval_count"), int):
            prompt = (prompt or 0) + metric["prompt_eval_count"]
        if isinstance(metric.get("eval_count"), int):
            output = (output or 0) + metric["eval_count"]
    return {"prompt": prompt, "output": output, "retries": retries}
