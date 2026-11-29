"""Offline deterministic arithmetic tests; models cannot influence these calculations."""

from decimal import Decimal
from typing import Any

import pytest
from pydantic import ValidationError

from trip_pilot.agent.budget import (
    BudgetInput,
    CostItem,
    ExchangeRate,
    calculate_budget,
    money,
    parse_price,
)


def item(**changes: Any) -> CostItem:
    return CostItem.model_validate(
        {
            "id": "hotel",
            "label": "Hotel",
            "original_price": "10 EUR",
            "currency": "EUR",
            "unit": "per_group_once",
            **changes,
        }
    )


def calc(items: list[CostItem] | None = None, **changes: Any) -> Any:
    return calculate_budget(
        BudgetInput.model_validate(
            {
                "items": [
                    entry.model_dump() for entry in (items if items is not None else [item()])
                ],
                "currency": "EUR",
                "budget": "100",
                "travelers": 2,
                "days": 3,
                **changes,
            }
        )
    )


@pytest.mark.parametrize(
    "unit,total",
    [
        ("per_person_day", "60"),
        ("per_person_once", "20"),
        ("per_group_day", "30"),
        ("per_group_once", "10"),
    ],
)
def test_explicit_price_units(unit: str, total: str) -> None:
    output = calc([item(unit=unit)])
    assert output.known_subtotal_min == total
    assert output.known_subtotal_max == total
    assert output.status == "within_budget"


def test_decimal_arithmetic_quantity_and_range() -> None:
    output = calc([item(original_price="EUR 0.10–0.30", unit="per_person_day", quantity=2)])
    assert Decimal(output.known_subtotal_min) == Decimal("1.20")
    assert Decimal(output.known_subtotal_max) == Decimal("3.60")
    assert output.itemized[0]["multiplier"] == 12


@pytest.mark.parametrize(
    "price,currency,expected",
    [
        ("Free", "EUR", (0, 0)),
        ("€10", "EUR", (10, 10)),
        ("HUF 4000", "HUF", (4000, 4000)),
        ("4000 Ft", "HUF", (4000, 4000)),
        ("10-15 EUR", "EUR", (10, 15)),
        ("12.50", "USD", (Decimal("12.50"), Decimal("12.50"))),
    ],
)
def test_supported_price_syntax(price: str, currency: str, expected: tuple[Any, Any]) -> None:
    assert parse_price(price, currency) == expected


@pytest.mark.parametrize(
    "price",
    [
        "",
        "unknown",
        "Free for children",
        "10 EUR adults; 5 EUR students",
        "1,000 EUR",
        "10 EUR + fee",
        "£10",
        "NaN",
        "-5",
        "1e3",
        "approximately 20 EUR",
    ],
)
def test_unsupported_price_is_unknown_not_zero(price: str) -> None:
    output = calc([item(original_price=price)])
    assert output.status == "partially_priced"
    assert output.unknown_costs == ["hotel"]
    assert output.itemized[0]["total_min"] is None
    assert output.known_subtotal_min == "0"


def test_free_admission_and_historical_prices_are_distinct() -> None:
    assert calc([item(original_price="Free")]).known_subtotal_max == "0"
    historical = calc([item(original_price="Free", origin="historical_source", source_refs=["e1"])])
    assert historical.status == "historical_estimate"
    assert historical.itemized[0]["source_refs"] == ["e1"]


@pytest.mark.parametrize(
    "field,value,unit",
    [
        ("travelers", None, "per_person_once"),
        ("days", None, "per_group_day"),
    ],
)
def test_missing_multiplier_remains_unknown(field: str, value: Any, unit: str) -> None:
    output = calc([item(unit=unit)], **{field: value})
    assert output.status == "partially_priced"
    assert output.itemized[0]["total_min"] is None


def test_ambiguous_unit_is_rejected() -> None:
    output = calc([item(unit="unknown")])
    assert output.status == "invalid"
    assert "ambiguous price unit" in output.errors[0]


def test_unknown_currency_is_not_inferred() -> None:
    assert calc([item(currency=None)]).status == "partially_priced"


def test_fx_requires_explicit_rate_and_preserves_reference() -> None:
    foreign = item(currency="USD", original_price="10 USD")
    assert calc([foreign]).unknown_costs == ["hotel"]
    rate = ExchangeRate(
        source_currency="USD", target_currency="EUR", rate="0.9", reference="user quote"
    )
    output = calc([foreign], exchange_rates=[rate.model_dump()])
    assert output.known_subtotal_min == "9.0"
    assert output.itemized[0]["exchange_rate"] == "0.9"


@pytest.mark.parametrize(
    "budget,status",
    [
        ("5", "over_budget"),
        ("12", "range_overlaps_budget"),
        ("20", "within_budget"),
        (None, "priced_no_budget"),
    ],
)
def test_budget_validation(budget: str | None, status: str) -> None:
    assert calc([item(original_price="10-15 EUR")], budget=budget).status == status


def test_known_lower_bound_over_budget_even_when_other_costs_unknown() -> None:
    output = calc([item(original_price="200 EUR"), item(id="meal", original_price="")])
    assert output.status == "over_budget"
    assert output.known_subtotal_min == "200"
    assert output.unknown_costs == ["meal"]


@pytest.mark.parametrize("value", ["NaN", "Infinity", "-1", "1e10", "1,000", "1000000000001"])
def test_invalid_money(value: str) -> None:
    with pytest.raises(ValueError):
        money(value)
    assert calc(budget=value).status == "invalid"


def test_reversed_range_duplicate_ids_and_bad_rate() -> None:
    assert calc([item(original_price="20-10 EUR")]).status == "invalid"
    assert calc([item(), item()]).status == "invalid"
    rate = {"source_currency": "USD", "target_currency": "EUR", "rate": "0", "reference": "user"}
    assert calc(exchange_rates=[rate]).status == "invalid"
    assert calc(items=[]).status == "partially_priced"


def test_typed_contracts_reject_bad_units_and_numeric_amounts() -> None:
    with pytest.raises(ValidationError):
        item(unit="per_ticket")
    with pytest.raises(ValidationError):
        BudgetInput(items=[], budget=100, currency="EUR")  # type: ignore[arg-type]


def test_original_prices_and_assumptions_survive() -> None:
    original = item(
        original_price="EUR 10–15", assumptions=["One stay"], source_refs=["revision:123"]
    )
    output = calc([original])
    assert output.itemized[0]["original_price"] == original.original_price
    assert output.itemized[0]["assumptions"] == ["One stay"]
    assert output.itemized[0]["source_refs"] == ["revision:123"]


def test_large_supported_amounts_do_not_round_under_default_decimal_context() -> None:
    foreign = item(
        original_price="999999999999.123456 USD",
        currency="USD",
        unit="per_person_day",
        quantity=1000,
    )
    rate = {
        "source_currency": "USD",
        "target_currency": "EUR",
        "rate": "999999999999.123456",
        "reference": "explicit test rate",
    }
    output = calc([foreign], days=3660, travelers=1000, exchange_rates=[rate])
    # An independent integer representation verifies exactness without relying on Decimal's context.
    scaled = 999999999999123456
    numerator = scaled * scaled * 1000 * 1000 * 3660
    whole, fraction = divmod(numerator, 10**12)
    expected = f"{whole}.{fraction:012d}".rstrip("0").rstrip(".")
    assert Decimal(output.known_subtotal_min) == Decimal(expected)
    assert output.exchange_rates[0].reference == "explicit test rate"
