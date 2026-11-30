"""Deterministic, explicitly scoped monetary arithmetic. No model dependency."""

import re
from decimal import Decimal, InvalidOperation, localcontext
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

Unit = Literal[
    "per_person_day",
    "per_person_night",
    "per_person_once",
    "per_group_day",
    "per_group_night",
    "per_group_once",
    "unknown",
]


def normalize_grouping(text: str) -> str:
    """Accept only unambiguous English comma thousands groups, preserving decimals."""
    return re.sub(
        r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?:\.\d+)?(?![\d.,])", lambda m: m[0].replace(",", ""), text
    )


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class CostItem(Contract):
    id: str = Field(min_length=1, max_length=80)
    label: str = Field(min_length=1, max_length=160)
    original_price: str = Field(max_length=300)
    currency: str | None = Field(default=None, pattern=r"^[A-Z]{3}$")
    unit: Unit
    quantity: int = Field(default=1, ge=1, le=1000)
    nights: int | None = Field(default=None, ge=1, le=3660)
    optional: bool = False
    origin: Literal["user", "historical_source", "unknown"] = "user"
    source_refs: list[str] = Field(default_factory=list, max_length=12)
    assumptions: list[str] = Field(default_factory=list, max_length=8)


class ExchangeRate(Contract):
    source_currency: str = Field(pattern=r"^[A-Z]{3}$")
    target_currency: str = Field(pattern=r"^[A-Z]{3}$")
    rate: str
    reference: str = Field(min_length=1, max_length=200)


class BudgetInput(Contract):
    items: list[CostItem] = Field(max_length=32)
    travelers: int | None = Field(default=None, ge=1, le=1000)
    days: int | None = Field(default=None, ge=1, le=3660)
    budget: str | None = None
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    exchange_rates: list[ExchangeRate] = Field(default_factory=list, max_length=16)


class BudgetOutput(Contract):
    status: str
    currency: str
    itemized: list[dict[str, object]]
    known_subtotal_min: str
    known_subtotal_max: str
    unknown_costs: list[str]
    errors: list[str]
    budget: str | None
    remaining_min: str | None
    remaining_max: str | None
    coverage: str
    assumptions: list[str]
    exchange_rates: list[ExchangeRate]


def money(value: str) -> Decimal:
    """Reject negative, nonfinite, exponent notation and ambiguous separators."""
    if not re.fullmatch(r"\d+(?:\.\d{1,6})?", value):
        raise ValueError("Amounts must be nonnegative decimal strings with a decimal point")
    try:
        number = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError("Invalid amount") from exc
    if not number.is_finite() or number > Decimal("1000000000000"):
        raise ValueError("Amount is not finite or exceeds the supported bound")
    return number


def parse_price(text: str, currency: str) -> tuple[Decimal, Decimal] | None:
    """Accept a single price, range or unconditional Free; preserve everything else as unknown.

    Supported: '10 EUR', 'EUR 10-15', '€10', 'HUF 4000', '4000 Ft', 'Free'.
    English comma thousands groups are accepted; ambiguous separators, category alternatives,
    fees and conditional offers require clarification.
    """
    cleaned = normalize_grouping(text.strip())
    if cleaned.casefold() == "free":
        return Decimal(0), Decimal(0)
    symbols = {"EUR": ["€"], "USD": ["$"], "GBP": ["£"], "HUF": ["Ft"]}
    names = [currency, *symbols.get(currency, [])]
    marker = "(?:" + "|".join(re.escape(name) for name in names) + ")"
    number = r"\d+(?:\.\d{1,6})?"
    pattern = rf"(?:{marker}\s*)?({number})(?:\s*[-–]\s*({number}))?(?:\s*{marker})?"
    match = re.fullmatch(pattern, cleaned, flags=re.IGNORECASE)
    if not match:
        return None
    lower = money(match[1])
    upper = money(match[2] or match[1])
    if upper < lower:
        raise ValueError("Price range maximum is below its minimum")
    return lower, upper


def calculate_budget(request: BudgetInput) -> BudgetOutput:
    """Calculate only the enumerated scope. Unknown costs are never assigned zero."""
    errors: list[str] = []
    unknown: list[str] = []
    rows: list[dict[str, object]] = []
    lower = Decimal(0)
    upper = Decimal(0)
    historical = False
    ceiling: Decimal | None = None
    rates: dict[str, Decimal] = {}
    try:
        ceiling = money(request.budget) if request.budget is not None else None
        if len({item.id for item in request.items}) != len(request.items):
            raise ValueError("Cost IDs must be unique")
        for rate in request.exchange_rates:
            if rate.target_currency != request.currency or rate.source_currency in rates:
                raise ValueError(
                    "Exchange rates must be unique direct rates into the output currency"
                )
            parsed = money(rate.rate)
            if parsed == 0:
                raise ValueError("Exchange rate must be positive")
            rates[rate.source_currency] = parsed
    except ValueError as exc:
        errors.append(str(exc))
    for item in request.items:
        row: dict[str, object] = item.model_dump()
        reason = ""
        total: tuple[Decimal, Decimal] | None = None
        try:
            price = parse_price(item.original_price, item.currency) if item.currency else None
            if item.origin == "unknown" or price is None:
                reason = "Unknown or unsupported source price; requires an explicit price/category"
            elif item.unit == "unknown":
                errors.append(f"{item.id}: ambiguous price unit")
                reason = "Ambiguous price unit"
            elif "person" in item.unit and request.travelers is None:
                reason = "Number of travelers is required"
            elif item.unit.endswith("day") and request.days is None:
                reason = "Number of days is required"
            elif item.unit.endswith("night") and item.nights is None:
                reason = "Number of accommodation nights is required"
            elif item.currency != request.currency and item.currency not in rates:
                reason = "No explicit exchange rate provided"
            else:
                multiplier = item.quantity
                if "person" in item.unit:
                    multiplier *= request.travelers or 1
                if item.unit.endswith("day"):
                    multiplier *= request.days or 1
                if item.unit.endswith("night"):
                    multiplier *= item.nights or 1
                rate_value = (
                    Decimal(1) if item.currency == request.currency else rates[item.currency]
                )
                # Enough precision for the bounded amounts, rates, quantities and item count.
                with localcontext() as context:
                    context.prec = 64
                    total = price[0] * multiplier * rate_value, price[1] * multiplier * rate_value
                    lower += total[0]
                    upper += total[1]
                historical = historical or item.origin == "historical_source"
                row["multiplier"] = multiplier
                row["exchange_rate"] = str(rate_value)
        except ValueError as exc:
            errors.append(f"{item.id}: {exc}")
            reason = str(exc)
        row["total_min"] = str(total[0]) if total else None
        row["total_max"] = str(total[1]) if total else None
        row["unknown_reason"] = reason or None
        if reason:
            unknown.append(item.id)
        rows.append(row)
    if errors:
        status = "invalid"
    elif ceiling is not None and lower > ceiling:
        status = "over_budget"
    elif unknown or not rows:
        status = "partially_priced"
    elif historical:
        status = "historical_estimate"
    elif ceiling is None:
        status = "priced_no_budget"
    elif upper > ceiling:
        status = "range_overlaps_budget"
    else:
        status = "within_budget"
    with localcontext() as context:
        context.prec = 64
        remaining_min = str(ceiling - upper) if ceiling is not None else None
        remaining_max = str(ceiling - lower) if ceiling is not None else None
    return BudgetOutput(
        status=status,
        currency=request.currency,
        itemized=rows,
        known_subtotal_min=str(lower),
        known_subtotal_max=str(upper),
        unknown_costs=unknown,
        errors=errors,
        budget=request.budget,
        remaining_min=remaining_min,
        remaining_max=remaining_max,
        coverage="Enumerated items only; unknown and unlisted costs are excluded from the known subtotal.",
        exchange_rates=request.exchange_rates,
        assumptions=[
            "User prices are supplied assumptions, not independently verified current offers.",
            "Wikivoyage prices are historical source claims, never verified current prices.",
            "Ranges are propagated without rounding; currency conversion uses only supplied direct rates.",
        ],
    )
