"""Deterministic conservative resale calculations used by FlipStation."""
from datetime import date, timedelta
from statistics import median, mean, quantiles
import math
import re


def condition_group(value):
    """Normalize common marketplace condition labels for conservative matching."""
    text = re.sub(r'[^a-z0-9]+', ' ', str(value or '').casefold()).strip()
    if not text:
        return None
    if 'part' in text or 'repair' in text:
        return 'parts'
    if 'open box' in text:
        return 'open box'
    if 'refurb' in text:
        return 'refurbished'
    if 'new' in text or 'sealed' in text:
        return 'new'
    if 'like new' in text:
        return 'used like new'
    for quality in ('excellent', 'very good', 'good', 'acceptable', 'fair', 'poor'):
        if quality in text:
            return 'used ' + quality
    if 'used' in text:
        return 'used'
    return text


def condition_matches(product_condition, comp_condition):
    expected = condition_group(product_condition)
    actual = condition_group(comp_condition)
    return not expected or (actual == expected and actual != 'parts')


def outlier_indices(values):
    """Return Tukey 1.5-IQR outlier positions when at least four prices exist."""
    try:
        prices = [float(value) for value in values]
    except (TypeError, ValueError, OverflowError):
        return set()
    if len(prices) < 4 or not all(math.isfinite(value) for value in prices):
        return set()
    quartiles = quantiles(prices, n=4, method='inclusive')
    first, third = quartiles[0], quartiles[2]
    spread = third - first
    low, high = first - 1.5 * spread, third + 1.5 * spread
    return {index for index, value in enumerate(prices) if value < low or value > high}


def calculate_metrics(product, comps, today=None):
    today = today or date.today()
    try:
        age_days = max(1, int(product['max_comp_age']))
        buy = float(product['buy_price'])
        fee_pct = float(product['fee_pct'])
        fee_fixed = float(product['fee_fixed'])
        outbound_shipping = float(product['outbound_shipping'])
        min_profit = float(product['min_profit'])
        min_roi = float(product['min_roi'])
        min_comps = max(1, int(product['min_comps']))
        if not all(math.isfinite(x) for x in (buy, fee_pct, fee_fixed, outbound_shipping, min_profit, min_roi)):
            raise ValueError('Non-finite product rule')
        if buy < 0 or not 0 <= fee_pct <= 100 or min(x for x in (fee_fixed, outbound_shipping, min_profit, min_roi)) < 0:
            raise ValueError('Invalid product rule')
    except (ValueError, TypeError, KeyError, OverflowError):
        return {'n': 0, 'median': 0.0, 'conservative': 0.0, 'profit': None,
                'mean': 0.0, 'outliers': 0, 'roi': None, 'decision': 'Invalid product rules', 'confidence': 'None'}
    cutoff = today - timedelta(days=age_days)
    expected_condition = product.get('condition', '')
    valid = []
    for comp in comps:
        try:
            sold = date.fromisoformat(comp['sold_date'])
            sold_price = float(comp['sold_price'])
            shipping = float(comp.get('buyer_shipping', 0) or 0)
        except (ValueError, TypeError, KeyError, AttributeError):
            continue
        if (bool(comp['exact_match']) and cutoff <= sold <= today
                and math.isfinite(sold_price) and math.isfinite(shipping)
                and sold_price >= 0 and shipping >= 0
                and condition_matches(expected_condition, comp.get('condition'))):
            valid.append((sold, sold_price + shipping, comp))

    ordered_valid = sorted(valid, key=lambda item: item[1])
    flagged = outlier_indices([price for _, price, _ in ordered_valid])
    included = [item for index, item in enumerate(ordered_valid) if index not in flagged]
    prices = sorted(price for _, price, _ in included)
    if not prices:
        return {'n': 0, 'median': 0.0, 'conservative': 0.0, 'profit': None,
                'mean': 0.0, 'outliers': len(flagged), 'roi': None, 'decision': 'Need comps', 'confidence': 'None'}

    # Nearest-rank 25th percentile is intentionally conservative for small samples.
    conservative = prices[max(0, math.ceil(0.25 * len(prices)) - 1)]
    fee = conservative * fee_pct / 100 + fee_fixed
    landed_cost = buy + fee + outbound_shipping
    profit = conservative - landed_cost
    roi = (profit / buy * 100) if buy > 0 else 0.0
    enough = len(prices) >= min_comps
    passed = enough and profit >= min_profit and roi >= min_roi
    if len(prices) >= 20:
        confidence = 'Higher sample'
    elif len(prices) >= 8:
        confidence = 'Moderate sample'
    else:
        confidence = 'Limited sample'
    decision = 'Eligible for review' if passed else ('Insufficient comps' if not enough else 'Below profit rules')
    return {'n': len(prices), 'n_before_outliers': len(valid), 'outliers': len(flagged),
            'median': median(prices), 'mean': mean(prices), 'conservative': conservative,
            'profit': profit, 'roi': roi, 'decision': decision, 'confidence': confidence}


def comparable_status(comp, max_age_days, today=None, product_condition=None):
    """Explain whether a stored sale is eligible for the current estimate."""
    today = today or date.today()
    try:
        sold = date.fromisoformat(str(comp['sold_date']))
    except (ValueError, TypeError, KeyError):
        return 'Invalid date'
    if sold > today:
        return 'Future date'
    if sold < today - timedelta(days=max(1, int(max_age_days))):
        return 'Too old'
    try:
        price = float(comp['sold_price'])
        shipping = float(comp.get('buyer_shipping', 0) or 0)
        if not math.isfinite(price) or not math.isfinite(shipping) or price < 0 or shipping < 0:
            return 'Invalid price'
    except (ValueError, TypeError, KeyError, AttributeError):
        return 'Invalid price'
    if not bool(comp.get('exact_match')):
        return 'Not exact match'
    if product_condition and not condition_matches(product_condition, comp.get('condition')):
        return 'Condition mismatch' if comp.get('condition') else 'Condition unknown'
    return 'Included'
