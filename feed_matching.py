"""Deterministic, explainable product matching for RSS discovery leads."""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Iterable, Mapping

_TOKEN = re.compile(r"[a-z0-9]+")


def normalize_text(value: Any) -> str:
    decomposed = unicodedata.normalize("NFKD", str(value or ""))
    raw = "".join(character for character in decomposed if not unicodedata.combining(character))
    return " ".join(_TOKEN.findall(raw.casefold()))


def _tokens(value: Any) -> set[str]:
    return {token for token in normalize_text(value).split() if len(token) > 1}


def match_product(title: str, summary: str, products: Iterable[Mapping[str, Any]], threshold: float = 0.82) -> dict[str, Any]:
    """Return a safe automatic match only when confidence and separation suffice.

    A matching SKU/UPC is strongest. Name matches use exact normalized phrases,
    token overlap, and coverage of the product name in the feed text. Generic
    category overlap alone cannot produce a candidate.
    """
    try:
        minimum = float(threshold)
    except (TypeError, ValueError):
        minimum = 0.82
    minimum = min(1.0, max(0.50, minimum))
    text = normalize_text(f"{title} {summary}")
    text_tokens = _tokens(text)
    ranked: list[dict[str, Any]] = []
    for product in products:
        name = normalize_text(product.get("name", ""))
        name_tokens = _tokens(name)
        if not name_tokens:
            continue
        sku = normalize_text(product.get("sku", ""))
        identifier_match = False
        evidence: list[str] = []
        if sku and len(sku) > 2 and re.search(rf"(?<![a-z0-9]){re.escape(sku)}(?![a-z0-9])", text):
            confidence = 1.0
            identifier_match = True
            evidence.append(f"Exact identifier match: {product.get('sku')}")
        else:
            overlap = len(name_tokens & text_tokens)
            jaccard = overlap / len(name_tokens | text_tokens) if name_tokens | text_tokens else 0.0
            coverage = overlap / len(name_tokens)
            phrase_match = bool(name and re.search(rf"(?<![a-z0-9]){re.escape(name)}(?![a-z0-9])", text))
            confidence = (0.97 if len(name_tokens) >= 2 else 0.78) if phrase_match else min(0.90, 0.48 * coverage + 0.42 * jaccard)
            if phrase_match:
                evidence.append("Product name appears as a complete phrase")
            elif overlap:
                evidence.append(f"{overlap} of {len(name_tokens)} product-name terms matched")
            if not phrase_match and coverage < 0.60:
                continue
        if product.get("category") and normalize_text(product["category"]) in text:
            evidence.append(f"Category also matches: {product['category']}")
        ranked.append({"product_id": int(product["id"]), "product_name": str(product["name"]),
                       "confidence": round(confidence, 3), "identifier_match": identifier_match, "evidence": evidence})
    ranked.sort(key=lambda row: (-row["confidence"], row["product_name"].casefold(), row["product_id"]))
    best = ranked[0] if ranked else None
    runner_up = ranked[1] if len(ranked) > 1 else None
    # Similar products often differ by a generation or bundle suffix. Require
    # a clear gap so a plausible runner-up is surfaced for manual review.
    ambiguous = bool(best and not best["identifier_match"] and runner_up and best["confidence"] - runner_up["confidence"] < 0.20)
    accepted = bool(best and best["confidence"] >= minimum and not ambiguous)
    return {"match": best if accepted else None, "best_candidate": best, "candidates": ranked[:5],
            "threshold": minimum, "ambiguous": ambiguous,
            "status": "matched" if accepted else ("uncertain" if best else "unmatched")}
