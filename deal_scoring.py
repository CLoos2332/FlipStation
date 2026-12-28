"""Transparent, evidence-gated resale opportunity scoring."""
from __future__ import annotations

import math
from datetime import date, timedelta
from statistics import median
from typing import Any, Mapping, Sequence
from resale_math import condition_group, outlier_indices


def _finite_nonnegative(value: Any, default: float = 0.0) -> float | None:
    try:
        number = float(default if value in (None, "") else value)
    except (TypeError, ValueError, OverflowError):
        return None
    return number if math.isfinite(number) and number >= 0 else None


def score_deal(
    acquisition_cost: float,
    sold_comps: Sequence[Mapping[str, Any]],
    *,
    fee_pct: float = 0.0,
    fee_fixed: float = 0.0,
    shipping_cost: float = 0.0,
    condition: str | None = None,
    min_comps: int = 3,
    max_comp_age: int = 90,
    today: date | None = None,
) -> dict[str, Any]:
    """Score only recent, completed, exact-condition sold evidence.

    The resale estimate is the nearest-rank 25th percentile of sale price plus
    buyer-paid shipping. Asking prices and records explicitly marked active are
    excluded. A missing sales sample always yields Insufficient evidence.
    """
    today = today or date.today()
    cost = _finite_nonnegative(acquisition_cost)
    fee_rate = _finite_nonnegative(fee_pct)
    fixed_fee = _finite_nonnegative(fee_fixed)
    shipping = _finite_nonnegative(shipping_cost)
    if cost is None or fee_rate is None or fee_rate > 100 or fixed_fee is None or shipping is None:
        return _invalid("Acquisition cost, fees, or shipping contain an invalid amount.")
    try:
        minimum = max(1, int(min_comps))
        max_age = max(1, int(max_comp_age))
    except (TypeError, ValueError, OverflowError):
        return _invalid("Comparable count and age rules must be valid whole numbers.")

    expected_condition = condition_group(condition)
    eligible: list[tuple[date, float]] = []
    rejected = {"active": 0, "non_exact": 0, "condition": 0, "invalid": 0, "stale": 0, "outlier": 0}
    all_records = 0
    for comp in sold_comps:
        if comp.get("active") or str(comp.get("listing_type", "")).casefold() == "active":
            rejected["active"] += 1
            continue
        all_records += 1
        try:
            sold_day = date.fromisoformat(str(comp.get("sold_date", "")))
        except (ValueError, TypeError):
            rejected["invalid"] += 1
            continue
        if sold_day > today:
            rejected["invalid"] += 1
            continue
        if sold_day < today - timedelta(days=max_age):
            rejected["stale"] += 1
            continue
        price = _finite_nonnegative(comp.get("sold_price"))
        buyer_shipping = _finite_nonnegative(comp.get("buyer_shipping"))
        if price is None or buyer_shipping is None:
            rejected["invalid"] += 1
            continue
        if not bool(comp.get("exact_match")):
            rejected["non_exact"] += 1
            continue
        comp_condition = condition_group(comp.get("condition"))
        if expected_condition and comp_condition != expected_condition:
            rejected["condition"] += 1
            continue
        if comp_condition == "parts":
            rejected["condition"] += 1
            continue
        eligible.append((sold_day, price + buyer_shipping))

    eligible.sort(key=lambda row: row[0])
    outliers = outlier_indices([price for _, price in eligible])
    rejected["outlier"] = len(outliers)
    accepted_before_outliers = len(eligible)
    eligible = [item for index, item in enumerate(eligible) if index not in outliers]
    prices = sorted(price for _, price in eligible)
    count = len(prices)
    if count:
        conservative = prices[max(0, math.ceil(count * 0.25) - 1)]
        median_price = float(median(prices))
        ages = [(today - sold_day).days for sold_day, _ in eligible]
        average_age = sum(ages) / len(ages)
        recent_count = sum(age <= 30 for age in ages)
        deviations = [abs(value - median_price) for value in prices]
        mad_ratio = (float(median(deviations)) / median_price) if median_price > 0 else 0.0
    else:
        conservative = median_price = average_age = mad_ratio = 0.0
        recent_count = 0

    expected_fees = conservative * fee_rate / 100 + fixed_fee
    expected_net = conservative - cost - expected_fees - shipping
    roi = expected_net / cost * 100 if cost > 0 else None

    profit_points = 25 if expected_net >= 100 else 20 if expected_net >= 50 else 14 if expected_net >= 25 else 6 if expected_net > 0 else 0
    roi_points = 15 if roi is not None and roi >= 100 else 12 if roi is not None and roi >= 50 else 8 if roi is not None and roi >= 25 else 4 if roi is not None and roi > 0 else 0
    count_points = 15 if count >= 10 else 12 if count >= 5 else 8 if count >= 3 else 0
    recency_points = 10 if average_age <= 30 else 7 if average_age <= 60 else 4 if average_age <= 90 else 0
    consistency_points = 15 if mad_ratio <= 0.10 else 12 if mad_ratio <= 0.20 else 9 if mad_ratio <= 0.35 else 5 if mad_ratio <= 0.60 else 2
    demand_points = 10 if recent_count >= 5 else 8 if recent_count >= 3 else 5 if recent_count >= 1 else 0
    exact_ratio = accepted_before_outliers / all_records if all_records else 0.0
    quality_points = 10 if exact_ratio >= 0.95 else 7 if exact_ratio >= 0.75 else 4 if exact_ratio >= 0.50 else 0

    components = {
        "net_profit": profit_points,
        "roi": roi_points,
        "comparable_count": count_points,
        "recency": recency_points,
        "price_consistency": consistency_points if count >= 2 else 0,
        "recent_sales": demand_points,
        "evidence_quality": quality_points,
    }
    score = sum(components.values())
    if count < minimum:
        classification = "Insufficient evidence"
    elif score >= 75:
        classification = "Strong opportunity"
    elif score >= 55:
        classification = "Potential opportunity"
    else:
        classification = "Weak opportunity"

    reasons = []
    if count:
        reasons.append(f"{count} qualifying exact completed sales; {recent_count} are from the last 30 days.")
        reasons.append(f"Conservative resale estimate is ${conservative:.2f}; median is ${median_price:.2f}.")
        reasons.append(f"After ${expected_fees:.2f} expected fees and ${shipping:.2f} shipping, expected net is ${expected_net:.2f}.")
        if roi is None:
            reasons.append("ROI is unavailable because acquisition cost is zero.")
        else:
            reasons.append(f"Expected ROI is {roi:.1f}% on ${cost:.2f} acquisition cost.")
        reasons.append(f"Median absolute price spread is {mad_ratio * 100:.1f}% of the median.")
    else:
        reasons.append("No qualifying exact, recent completed sales were available; asking prices do not count as sold evidence.")
    excluded = sum(rejected.values())
    if excluded:
        details = ", ".join(f"{n} {label}" for label, n in rejected.items() if n)
        reasons.append(f"Excluded {excluded} records: {details}.")
    if count < minimum:
        reasons.append(f"At least {minimum} qualifying sold records are required; this score is insufficient evidence.")
    elif recent_count == 0:
        reasons.append("No qualifying sales in the last 30 days, so recent demand is not established.")

    return {
        "score": score if count >= minimum else None,
        "classification": classification,
        "components": components,
        "qualifying_comps": count,
        "recent_sales_30d": recent_count,
        "conservative_resale": conservative if count else None,
        "median_resale": median_price if count else None,
        "expected_fees": expected_fees if count else None,
        "expected_net_profit": expected_net if count else None,
        "expected_roi": roi if count else None,
        "price_mad_ratio": mad_ratio if count else None,
        "rejected": rejected,
        "reasons": reasons,
    }


def _invalid(reason: str) -> dict[str, Any]:
    return {
        "score": None,
        "classification": "Insufficient evidence",
        "components": {},
        "qualifying_comps": 0,
        "recent_sales_30d": 0,
        "conservative_resale": None,
        "median_resale": None,
        "expected_fees": None,
        "expected_net_profit": None,
        "expected_roi": None,
        "price_mad_ratio": None,
        "rejected": {},
        "reasons": [reason],
    }
